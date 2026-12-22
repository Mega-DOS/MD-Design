# Scheduling priorities for a responsive personal computer

*Co-authored by Mega-DOS contributors and OpenAI Codex.*

**Planning research.** While a build occupies the machine, the user presses a key, music keeps playing and the window compositor prepares the next frame. Which work should run first?

The keystroke starts an unpredictable burst of work. Its latency includes any service the editor has to call. Playback and composition have recurring deadlines even when the user is away. The audio device needs more samples before it runs out. The compositor needs a frame in time for presentation. A priority says who goes first when several threads can run. A budget says how much CPU time they may consume at that priority. A deadline says when the result is due.

**Recommendation for [07 K4](../docs/specs/07-microkernel-and-hal.md#k4--threads-scheduling-and-faults).** Start with the [QNX](#qnx-os-80) model of priority-driven dispatch and synchronous message passing. Use one scheduler for the compiler, the editor and the services they call. Test how far that gets us on one core in 16 MiB before borrowing more machinery. The table collects ideas to revisit if a trace shows a problem.

| System | Idea to try in Mega-DOS | Where to be careful |
| --- | --- | --- |
| [macOS](#macos) | Let short bursts jump ahead while protecting progress for other jobs. Treat related audio workers as one stream. | An internal scheduler deadline and the device’s next buffer deadline mean different things. |
| [QNX](#qnx-os-80) | Follow a blocked caller to the service that can unblock it. | An inherited priority can outlive the request or interfere with the receiver’s budget. |
| [Windows](#windows) | Separate automatic input boosts from multimedia scheduling. | Trust the input path. An application can create its own timer traffic. |
| [Linux](#linux) | Test whether there is enough capacity before accepting recurring work. | Include driver and service CPU time in the estimate. |

## macOS

Apple’s [Mac quality of service guide](https://developer.apple.com/library/archive/documentation/Performance/Conceptual/power_efficiency_guidelines_osx/PrioritizeWorkAtTheTaskLevel.html) describes automatic user-interactive quality of service (QoS) for an application’s main thread. User-initiated work, such as opening a document, ranks below that, followed by default, utility and background work. QoS influences CPU scheduling, I/O and timer latency. [Applications can also select a QoS](https://developer.apple.com/documentation/dispatch/dispatch_get_global_queue), so the label alone cannot establish that input occurred.

Apple’s [Clutch scheduler design in XNU 12377.121.6](https://github.com/apple-oss-distributions/xnu/blob/xnu-12377.121.6/doc/scheduler/sched_clutch_edge.md) describes three decisions for time sharing on a CPU cluster.

1. Choose a priority class roughly corresponding to QoS. The scheduler gives each class an internal deadline. A higher class can jump ahead briefly for a burst. The [selection code](https://github.com/apple-oss-distributions/xnu/blob/xnu-12377.121.6/osfmk/kern/sched_clutch.c#L848-L921) also protects a starved lower class for one time slice.
2. Choose a thread group within that class. The group’s priority reflects its highest eligible thread and how much time the group spent voluntarily blocked compared with time on the CPU. A build with many workers accumulates CPU use across those workers in the same group and class.
3. Choose a thread within the group. CPU use and competition within that group and class reduce a busy thread’s scheduling priority.

When a thread waits for a service, [synchronous XPC](https://developer.apple.com/documentation/xpc/xpc_connection_send_message_with_reply_sync%28_%3A_%3A%29) supports priority inversion avoidance. Apple cautions that the call can still block indefinitely.

Clutch’s class deadlines govern access to the CPU. The [XNU priority table](https://github.com/apple-oss-distributions/xnu/blob/xnu-12377.121.6/osfmk/kern/sched.h#L83-L159) puts the default base at 31 and reserves 96–127 for real-time work. A separate [Mach time constraint policy](https://raw.githubusercontent.com/apple-oss-distributions/xnu/xnu-12377.121.6/osfmk/mach/thread_policy.h) describes the period, computation time and allowed elapsed time for a real-time thread. [XNU’s safeguard](https://github.com/apple-oss-distributions/xnu/blob/xnu-12377.121.6/osfmk/kern/priority.c#L148-L185) can demote a real-time thread that exceeds a kernel computation threshold.

Since macOS 11, [Audio Workgroups](https://developer.apple.com/documentation/audiotoolbox/understanding-audio-workgroups) let the audio server, application and plug-ins identify threads working toward one deadline. [Core Audio reports each cycle’s timing](https://developer.apple.com/videos/play/wwdc2020/10224/) so the system can adjust CPU placement and speed. [Apple’s rendering example](https://developer.apple.com/documentation/xcode/understanding-hitches-in-your-app) shows why measuring the editor alone misses delays. An application can submit its update on time and the render server or GPU can still finish late.

## QNX OS 8.0

QNX runs the [highest-priority eligible ready thread](https://www.qnx.com/developers/docs/8.0/com.qnx.doc.neutrino.sys_arch/topic/kernel_Scheduling_priority.html). [FIFO and round-robin](https://www.qnx.com/developers/docs/8.0/com.qnx.doc.neutrino.sys_arch/topic/kernel_SchedulingAlgorithms.html) resolve ties. A continuously runnable higher-priority thread can starve lower ones. The [default unprivileged range](https://www.qnx.com/developers/docs/8.0/com.qnx.doc.neutrino.user_guide/topic/limits_OtherLimits.html) is 1–63. Higher levels require the `PROCMGR_AID_PRIORITY` ability. Ordinary threads must stay below the clock interrupt thread, normally at 254.

Consider an editor waiting for a file service. Under [message priority inheritance](https://www.qnx.com/developers/docs/8.0/com.qnx.doc.neutrino.sys_arch/topic/ipc_Priority_inheritance_messages.html), the server receives pending requests in priority order and takes the sender’s priority. QNX caps inheritance at the highest unprivileged level when the receiver lacks the priority ability. Receiving a build request can also lower the worker’s priority below its usual setting.

**Why keep the priority after reply?** [QNX’s explanation](https://www.qnx.com/developers/docs/7.1/com.qnx.doc.neutrino.getting_started/topic/s1_msg_Priority_inheritance_trick.html) considers the common loop in which the worker immediately receives again. If it blocks, it consumes no CPU. The next message supplies a fresh priority. A worker with independent housekeeping can explicitly change priority before starting it. The guide gives no RAM saving as the reason.

Mega-DOS adopts that behavior in [07 K4](../docs/specs/07-microkernel-and-hal.md#message-priority-inheritance). A server can keep running without ever replying, so restoring priority on reply would leave that case unprotected. A grant defines the receiver’s ceiling. Automatic input preference retains its original time limit across calls. Neither rule guarantees that lower priorities will get CPU time.

If every worker is busy when the editor calls, [server boost](https://www.qnx.com/developers/docs/8.0/com.qnx.doc.neutrino.sys_arch/topic/ipc_Server_boost.html) can raise one worker associated with the channel before it receives the request. Otherwise a third thread could preempt the busy worker indefinitely. The kernel reassesses the boost at the next receive. QNX warns that the chosen worker may still leave the editor waiting.

[Sporadic scheduling](https://www.qnx.com/developers/docs/8.0/com.qnx.doc.neutrino.sys_arch/topic/kernel_Sporadic_scheduling.html) drops a thread to a lower priority when it consumes its budget. It can still run there until replenishment. QNX allows one pending replenishment per thread. Separately, [QNX’s media example](https://www.qnx.com/developers/docs/8.0/com.qnx.doc.neutrino.sys_arch/topic/what_is_realtime.html) paces playback by waking, processing one frame and sleeping again. [Screen](https://www.qnx.com/developers/docs/8.0/com.qnx.doc.screen/topic/manual/cscreen_config_intro.html) gives the framebuffer update thread its own configurable priority, 15 by default.

[QNX warns that priority inheritance can interfere with sporadic scheduling](https://www.qnx.com/developers/docs/8.0/com.qnx.doc.neutrino.sys_arch/topic/kernel_Sporadic_scheduling.html). It recommends suppressing message inheritance on those server channels. For Mega-DOS this is a reason to test an exhausted mixer receiving an interactive Stop request. The command needs prompt handling. Finishing a backlog of mixes at the command’s priority would defeat the budget.

## Windows

Win32 combines process class and relative thread priority into a [base priority](https://learn.microsoft.com/en-us/windows/win32/procthread/scheduling-priorities). A normal thread in a normal process starts at 8. [Dynamic boosts](https://learn.microsoft.com/en-us/windows/win32/procthread/priority-boosts) apply below 16. Keyboard, mouse and even timer messages can boost the thread owning the window. Completing an I/O wait can also trigger a boost. Each completed time slice removes one level until the thread reaches its base.

Threads can register with the [Multimedia Class Scheduler Service](https://learn.microsoft.com/en-us/windows/win32/procthread/multimedia-class-scheduler-service) under profiles such as Audio, Playback and Window Manager. Its High category, intended for Pro Audio, uses priorities 23–26. Threads that exhaust their CPU quota fall to 1–7. Microsoft [warns against putting an entire process in the real-time class](https://learn.microsoft.com/en-us/windows/win32/api/processthreadsapi/nf-processthreadsapi-setpriorityclass) because it can delay mouse input and disk flushing.

[Low-latency audio on Windows](https://learn.microsoft.com/en-us/windows-hardware/drivers/audio/low-latency-audio) also accounts for resources outside the application. Drivers can register stream-related threads and interrupts so the system can reduce interference while rendering small buffers. Include driver wakeup and device completion in a Mega-DOS trace.

## Linux

For ordinary work, [nice values](https://man7.org/linux/man-pages/man7/sched.7.html) from −20 to +19 influence CPU share. Lower numbers favor the thread. Starting in Linux 6.6, the fair scheduler began using [Earliest Eligible Virtual Deadline First](https://docs.kernel.org/scheduler/sched-eevdf.html). Among tasks due a share of CPU time, an earlier virtual deadline wins. A shorter requested slice can help an interactive task run sooner. Virtual time measures fairness independently of display or audio timing.

[FIFO and round-robin](https://man7.org/linux/man-pages/man7/sched.7.html) use real-time priorities 1–99, subject to privilege or the caller’s real-time priority limit. The privileged [`SCHED_DEADLINE` policy](https://docs.kernel.org/scheduler/sched-deadline.html) checks capacity when admitting work, schedules by earliest deadline and throttles a thread that exhausts its runtime until replenishment. [Priority inheritance mutexes](https://docs.kernel.org/locking/rt-mutex.html) can carry a waiting thread’s priority through a chain of lock owners.

Desktop policy varies. [PipeWire 1.6](https://docs.pipewire.org/1.6/page_module_rt.html) can seek real-time priority for audio processing through a system service if its own limit is insufficient. [GNOME Mutter 48.0](https://raw.githubusercontent.com/GNOME/mutter/48.0/src/backends/native/meta-kms.c) normally requests high priority for its display mode-setting thread, with real-time priority a separate option.

## What the evidence supports

Apple gives a concrete account of how to favor short bursts while preserving background progress. Windows documents the most direct example here of preference triggered by window input. QNX shows what can happen on both sides of a service call. Linux makes the cost of admitting recurring work explicit. These sources provide no comparable measurements of input latency, audio underruns or missed presentations under the same load. Which system is best tuned for a personal computer remains open.

Two measurements illustrate how easily a comparison can mislead.

- In [Peeknext’s macOS investigation](https://peeknext.com/research/investigating-macos-latency/), a minimal Qt editor at 60 Hz had a 95th-percentile input-to-display delay of 37.7 ms when opened normally and 20.5 ms when its executable was launched directly from Terminal. The author used 200 events per run and could not isolate the cause. A difference of about one refresh interval on the same machine is a reason to control presentation and launch conditions.
- [Wang and colleagues’ 2010 audio measurements](https://webspace.qmul.ac.uk/yonghaow/paper/AES128DAWlatency201005.PDF#page=8) found their lowest latency on one Linux configuration. They also observed loss and distortion under processing load at low latency. Those systems are historical. The useful lesson is to measure output quality alongside latency.

## What to try on Mega-DOS

**First measure a keystroke during a build.** Run [07-M through 07-R, 07-T and 07-U](../docs/specs/07-microkernel-and-hal.md#acceptance-cases) with strict priority, round-robin among equals, capped message inheritance and a boost for a busy receiver. Follow input from interrupt to console output. For each wait distinguish time ready but off CPU, time queued for a receiver, time inside the service and time waiting for hardware. Trace cancellation as well as a successful reply. Use bounded trace storage and account for its cost.

A file server illustrates why the distinction matters. Suppose it has accepted a low-priority build request. A medium-priority compiler could prevent it from reaching its next receive while the editor waits at high priority. Trace whether the [server boost](#qnx-os-80) raises the right worker above the compiler, how long the boost lasts and whether the worker was waiting for hardware all along.

### When to try another mechanism

| Repeatable observation | Smallest experiment worth comparing |
| --- | --- |
| A busy service still delays input because the boosted worker cannot reach receive. | Test keeping one worker ready to receive. Count its stack and other memory against the same 16 MiB limit. |
| Increasing the number of build threads crowds out equally ranked jobs. | Compare rotation by job at that priority with rotation by thread. |
| A higher-priority worker monopolizes the CPU. | Check its grant and why it failed to block. If legitimate bursts still starve other work, test a limit on time at the elevated priority. |
| Periodic workers repeatedly miss buffers or frames while ready to run. | Vary fixed priorities first. If no order works across the measured loads, compare a deadline policy. Test CPU budgets separately if overruns are the problem. |

**Decision rule.** Reproduce the failure, change one thing and rerun the same workload on the same machine. Compare input-to-output p99 and worst delay, build throughput and longest stall. Count kernel code bytes, persistent bytes per thread and endpoint, peak RAM and CPU time spent scheduling and passing messages. Include the new state that cancellation, revocation and faults must unwind. Keep the simpler design unless the change reliably fixes a measured problem at an acceptable cost and still passes the responsiveness, authority and integrity checks.

### Later audio and display experiment

For 07-S, vary input timing against the buffer and display cycles. Keep the same buffer size, refresh cadence and workload for each comparison. Report underruns, missed presentations and worst lateness alongside input latency. Try Stop during a mixer overrun. A prompt response must still respect device ownership of outstanding buffers. Synthetic work can expose scheduling problems. Use actual output to assess the listening and viewing experience.

**One scheduling decision.** Suppose three independent tasks become ready together on one core. The audio refill takes 1 ms and is due in 2 ms. Input handling takes 2 ms. A frame already being prepared takes 2 ms and is due in 6 ms. Assume known costs, run each task to completion and ignore switching costs. These are illustrative inputs.

| Order | Input handled | Audio ready | Frame ready |
| --- | --- | --- | --- |
| Input, audio, frame | 2 ms | 3 ms, late | 5 ms |
| Audio, frame, input | 5 ms | 1 ms | 3 ms |
| Audio, input, frame | 3 ms | 1 ms | 5 ms |

If the frame is due in 4 ms, the second order becomes the only one of these three that meets both deadlines. The example measures completion of the input handler. Seeing the result can require another presentation. Hardware waits, concurrent arrivals, uncertain costs and preemption belong in the experiment. These examples alone cannot justify putting deadline calculations in the microkernel.
