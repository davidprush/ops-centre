// ops-web-launch (0.13.3): the program inside Ops Web.app. It starts the program named by its arguments as a child,
// passes the signals launchd sends on to it, waits, and exits with the child's status.
//
// Why it exists: macOS Local Network privacy is decided per program. A LaunchAgent that runs a bare command line tool
// (the venv python) gets no prompt and no entry in System Settings > Privacy & Security > Local Network, and its
// connections to AirHub fail with No route to host. Run from inside an app bundle, the job is a named app (Ops Web), the
// child inherits that identity, and macOS asks once and lists it. This program reads nothing, writes nothing and opens
// no connection of its own.
import Darwin
import Foundation

let args = Array(CommandLine.arguments.dropFirst())

func say(_ text: String) {
    FileHandle.standardError.write(Data(("ops-web-launch: " + text + "\n").utf8))
}

guard let program = args.first else {
    say("no program given")
    exit(64)
}
guard access(program, X_OK) == 0 else {
    say("cannot run " + program)
    exit(127)
}

var cargs: [UnsafeMutablePointer<CChar>?] = args.map { strdup($0) }
cargs.append(nil)
var child: pid_t = 0
let spawned = posix_spawn(&child, program, nil, nil, cargs, environ)
guard spawned == 0 else {
    say("could not start the program (error " + String(spawned) + ")")
    exit(126)
}

var sources: [DispatchSourceSignal] = []
for sig in [SIGTERM, SIGINT, SIGHUP] {
    signal(sig, SIG_IGN)
    let src = DispatchSource.makeSignalSource(signal: sig, queue: DispatchQueue.global())
    src.setEventHandler { kill(child, sig) }
    src.resume()
    sources.append(src)
}

var status: Int32 = 0
while waitpid(child, &status, 0) == -1 && errno == EINTR {}
let low = status & 0x7f
if low == 0 {
    exit((status >> 8) & 0xff)
}
exit(128 + low)
