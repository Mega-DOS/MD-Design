#!/usr/bin/env python3
"""Host comparison for research/native-compiler.md. Requires a local TinyCC build.

Co-authored by Mega-DOS contributors and OpenAI Codex.
"""
import argparse
import os
from pathlib import Path
import re
from statistics import median
import subprocess
import sys
import tempfile


CASES = {
    'LP64': '_Static_assert(sizeof(int)==4 && sizeof(long)==8 && sizeof(void*)==8,"LP64");',
    'loop': 'int f(int n){for(int i=0;i<8;i++) n ^= i; return n;}',
    'pair': ('struct pair {void *p; unsigned long n;}; '
             'struct pair f(int a,int b,int c,int d,int e,int f,int g,struct pair x){return x;}'),
    'immutable': 'int a(int n){return n;} static int (*const t[])(int)={a}; int f(int i){return t[0](i);}',
    'mutable': 'int a(int n){return n;} static int (*t[])(int)={a}; int f(int i){return t[0](i);}',
    'recursion': 'int f(int n){return n>0 ? f(n-1) : 0;}',
    'macro': '#define S(x) ((x) + 2)\nint f(int n){return S(n);}',
    'generic': 'int f(void){return _Generic(1, int: 3, default: 0);}',
    'bool': 'bool f(void){return true;}',
    'constexpr': 'constexpr unsigned n=4; int a[n];',
    'static_assert': 'static_assert(1);',
    'fixed_enum': 'enum op : unsigned char { A=255 }; _Static_assert(sizeof(enum op)==1,"size");',
    'nullptr': 'int *p = nullptr;',
    'typeof_unqual': 'const int a=1; typeof_unqual(a) b; void f(void){ b=2; }',
    'ckd': '#include <stdckdint.h>\nint f(unsigned long *r,int a,unsigned b){return ckd_mul(r,a,b);}',
    'bitint': 'unsigned _BitInt(13) f(unsigned _BitInt(13) x){return x;}',
    'vaopt': '#define A(x,...) ((x) __VA_OPT__(+ __VA_ARGS__))\n_Static_assert(A(1)==1 && A(1,2)==3,"vaopt");',
    'digits': "unsigned n=0b1000'0000;",
    'auto': 'int f(void){auto x = 3;return x;}',
    'empty': 'int a[2]={};',
    'version': '_Static_assert(__STDC_VERSION__ >= 202311L,"C23");',
}


def probe(command, work):
    """Test ordinary C acceptance, including recursion and writable dispatch."""
    failed = []
    for name, source in CASES.items():
        path = work / (name + '.c')
        path.write_text(source + '\n')
        result = subprocess.run([*command, '-std=c23', '-c', str(path), '-o', str(path.with_suffix('.o'))],
                                capture_output=True, text=True)
        if result.returncode < 0:
            raise RuntimeError(f'{name} terminated by signal {-result.returncode}')
        if result.returncode:
            failed.append(name)
            print(name, result.returncode, result.stderr.strip())
    print(command[0], len(CASES) - len(failed), 'accepted of', len(CASES), 'failed', failed)
    result = subprocess.run([*command, '-S', str(work / 'loop.c'), '-o', str(work / 'loop.s')],
                            capture_output=True, text=True)
    print('Assembly output:', result.returncode, result.stderr.strip())


def cycles(ir):
    """Estimate direct-call cycles in two source files using Clang's textual IR."""
    files = dict(re.findall(r'!(\d+) = !DIFile\(filename: "([^"]*)"', ir))
    locations = dict(re.findall(r'!(\d+) = (?:distinct )?!DISubprogram\(.*?file: !(\d+)', ir))
    graph = {}
    name = None
    for line in ir.splitlines():
        if line.startswith('define '):
            name, dbg = re.search(r'@([^(]+)\(.*!dbg !(\d+)', line).groups()
            if Path(files[locations[dbg]]).name in {'tccpp.c', 'tccgen.c'}:
                graph[name] = set()
        elif line == '}':
            name = None
        elif name in graph and (match := re.search(r'\bcall\b.*?@([\w.$]+)\(', line)):
            graph[name].add(match.group(1))
    if not graph:
        raise ValueError('Expected debug information for the single-source TinyCC build')
    # A function occurs on a cycle if a nonempty path leads back to it.
    def reachable(start):
        seen = set()
        todo = [start]
        while todo:
            for target in graph[todo.pop()]:
                if target in graph and target not in seen:
                    seen.add(target)
                    todo.append(target)
        return seen

    paths = {f: reachable(f) for f in graph}
    groups = {frozenset(g for g in paths[f] if f in paths[g]) for f in graph if f in paths[f]}
    self_calls = sorted(f for f, calls in graph.items() if f in calls)
    print('Functions:', len(graph), 'direct self-calls:', len(self_calls), self_calls)
    print('Functions on cycles:', sum(map(len, groups)), 'group sizes:', sorted(map(len, groups), reverse=True))


def rebuild(source, build, work):
    """Rebuild the Darwin driver with its configured SDK and existing runtime."""
    sources = 'tcc libtcc tccpp tccgen tccdbg tccelf tccasm tccrun arm64-gen arm64-link arm64-asm tccmacho'
    options = ['-B' + str(build), '-I' + str(source / 'include'), '-I' + str(build)]
    libraries = ['-lm', '-ldl', '-lpthread']

    def run(compiler, args):
        argv = [str(compiler), *options, *args]
        pid = os.posix_spawn(argv[0], argv, os.environ)
        _, status, usage = os.wait4(pid, 0)
        if status:
            raise RuntimeError(f'Failed: {argv} (wait status {status})')
        return usage.ru_maxrss / 2**20

    driver = str(source / 'tcc.c')
    # Use simple output names in a private directory for Darwin's ad-hoc signing step.
    previous = Path.cwd()
    try:
        os.chdir(work)
        compiler = build / 'tcc'
        for gen in ('gen1', 'gen2', 'gen3'):
            run(compiler, [driver, *libraries, '-o', gen])
            compiler = work / gen
        run(compiler, ['-c', driver, '-o', 'reference.o'])
        expected = Path('reference.o').read_bytes()
        compiler = work / 'gen2'
        run(compiler, ['-c', driver, '-o', 'check.o'])
        if Path('check.o').read_bytes() != expected:
            raise ValueError('gen2 and gen3 emitted different compiler objects')
        peaks = {'combined': [], 'separate': [], 'final link': []}
        for i in range(5):
            for mode in (['combined', 'separate'] if i % 2 == 0 else ['separate', 'combined']):
                output = f'{mode}{i}'
                if mode == 'combined':
                    peak = run(compiler, [driver, *libraries, '-o', output])
                else:
                    objects = []
                    costs = []
                    for name in sources.split():
                        objects.append(f'{name}.o')
                        costs.append(run(compiler, ['-DONE_SOURCE=0', '-c', str(source / (name + '.c')),
                                                    '-o', objects[-1]]))
                    link = run(compiler, [*sorted(objects), *libraries, '-o', output])
                    peaks['final link'].append(link)
                    peak = max(link, *costs)
                peaks[mode].append(peak)
                run(work / output, ['-c', driver, '-o', 'check.o'])
                if Path('check.o').read_bytes() != expected:
                    raise ValueError(f'{output} emitted a different compiler object')
        for name, samples in peaks.items():
            print(name, 'peak RSS in MiB:', samples, 'median', median(samples))
        print('Compared gen2, gen3 and ten rebuilds. Matching compiler object bytes:', len(expected))
    finally:
        os.chdir(previous)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('source', type=Path, help='TinyCC source directory')
    parser.add_argument('build', type=Path, help='configured and built TinyCC directory')
    parser.add_argument('--compiler', default='tcc', help='executable name within build')
    parser.add_argument('--rebuild', action='store_true', help='build and run local TinyCC generations on arm64 macOS')
    args = parser.parse_args()
    source, build = args.source.resolve(), args.build.resolve()
    if args.rebuild and (sys.platform != 'darwin' or os.uname().machine != 'arm64'):
        parser.error('--rebuild requires arm64 macOS')
    with tempfile.TemporaryDirectory() as tmp:
        work = Path(tmp)
        probe([str(build / args.compiler), '-B' + str(build), '-I' + str(source / 'include')], work)
        probe(['clang'], work)
        for flags in ([], ['-DCONFIG_TCC_BCHECK=0', '-DCONFIG_TCC_BACKTRACE=0']):
            print('Clang IR flags:', flags)
            ir = subprocess.check_output(['clang', '-O0', '-g', '-I' + str(build), *flags, '-S',
                                          '-emit-llvm', str(source / 'tcc.c'), '-o', '-'], text=True)
            cycles(ir)
        if args.rebuild:
            rebuild(source, build, work)


if __name__ == '__main__':
    main()
