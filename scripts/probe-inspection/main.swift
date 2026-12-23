// Co-authored by Mega-DOS contributors and OpenAI Codex.
import Inspection

struct Failure: Error {
    let status: Int32
}

struct ReportPage: RandomAccessCollection {
    private let raw: Page

    init(_ result: Page) throws {
        guard result.count <= 2, result.more <= 1 else { throw Failure(status: 1) }
        raw = result
    }

    var startIndex: Int { 0 }
    var endIndex: Int { Int(raw.count) }
    subscript(i: Int) -> Field {
        precondition(indices.contains(i))
        return i == 0 ? raw.first : raw.second
    }
    var more: Bool { raw.more != 0 }
}

protocol InspectionSource {
    func inspect(page: UInt32) throws -> ReportPage
}

struct Job: InspectionSource {
#if WITH_OBJC
    private let proxy: any Inspectable
    init(grant: UInt32) { proxy = JobProxy(grant: grant) }
#else
    let grant: UInt32
#endif
    func inspect(page: UInt32) throws -> ReportPage {
        var result = Page()
#if WITH_OBJC
        let status = proxy.inspect(page: page, into: &result)
#else
        let status = inspect_page(grant, page, &result)
#endif
        guard status == 0 else { throw Failure(status: status) }
        return try ReportPage(result)
    }
}

func expectFailure(_ value: some InspectionSource, _ page: UInt32, _ status: Int32) throws {
    do {
        _ = try value.inspect(page: page)
        fatalError("unexpected access")
    } catch let error as Failure {
        precondition(error.status == status)
    }
}

let limited = Job(grant: 1)
let full = Job(grant: 2)
try expectFailure(Job(grant: 0), 0, 4)
let basic = try limited.inspect(page: 0)
let prior = try full.inspect(page: 0)
precondition(!basic.more && prior.more && prior.count == 2)
try expectFailure(limited, 1, 4)
try expectFailure(limited, 2, 4)
try expectFailure(limited, 99, 4)
let guarantee = try full.inspect(page: 1)
let usage = try full.inspect(page: 2)
let mib: UInt32 = 1024 * 1024
precondition(guarantee.more && guarantee.map(\.key) == [3, 4])
precondition(guarantee.map(\.value) == [4 * mib, 7 * mib])
precondition(!usage.more && usage.map(\.key) == [5, 6])
precondition(usage.map(\.value) == [5 * mib, 6 * mib])
try expectFailure(full, 3, 1)
revoke_detail()
try expectFailure(full, 1, 3)
try expectFailure(full, 2, 3)
precondition(usage.reversed().map(\.value) == [6 * mib, 5 * mib])
let current = try limited.inspect(page: 0)
precondition(current.map(\.key) == [1, 2] && current.map(\.value) == [7, 1])
precondition(prior.map(\.key) == [1, 2] && prior.reversed().map(\.key) == [2, 1])
print("Job guarantees, current usage, filtering, revocation and repeated traversal passed.")
