// DENBOX Microphone: passes microphone sound to the DENBOX app that opened it, over a private local socket.
// It stores nothing, has no network code, and quits as soon as the app closes the connection.
// Messages: one letter (J = JSON status, A = 16 kHz mono 16-bit sound), four bytes of length, then the data.
import AVFoundation
import AppKit

let arguments = CommandLine.arguments
guard arguments.count >= 2 else { exit(2) }
signal(SIGPIPE, SIG_IGN)
let link = socket(AF_UNIX, SOCK_STREAM, 0)
var address = sockaddr_un()
address.sun_family = sa_family_t(AF_UNIX)
let path = Array(arguments[1].utf8)
guard path.count < MemoryLayout.size(ofValue: address.sun_path) else { exit(2) }
withUnsafeMutableBytes(of: &address.sun_path) { $0.copyBytes(from: path) }
let joined = withUnsafePointer(to: &address) { $0.withMemoryRebound(to: sockaddr.self, capacity: 1) { connect(link, $0, socklen_t(MemoryLayout<sockaddr_un>.size)) } }
guard joined == 0 else { exit(3) }

let outbox = DispatchQueue(label: "send")
func deliver(_ kind: Character, _ data: Data) {
    outbox.async {
        var packet = Data([kind.asciiValue!]); var size = UInt32(data.count).bigEndian
        withUnsafeBytes(of: &size) { packet.append(contentsOf: $0) }
        packet.append(data)
        packet.withUnsafeBytes { raw in
            var sent = 0
            while sent < raw.count {
                let n = write(link, raw.baseAddress! + sent, raw.count - sent)
                if n <= 0 { exit(0) }
                sent += n
            }
        }
    }
}
func status(_ text: String) { deliver("J", try! JSONSerialization.data(withJSONObject: ["status": text])) }
func finish(_ text: String) { status(text); outbox.async { exit(0) } }

// The app never sends anything; the end of the connection means stop listening.
Thread.detachNewThread { var b: UInt8 = 0; while read(link, &b, 1) > 0 {}; exit(0) }

let engine = AVAudioEngine()
func listen() {
    let input = engine.inputNode, from = input.outputFormat(forBus: 0)
    guard from.sampleRate > 0, from.channelCount > 0,
          let to = AVAudioFormat(commonFormat: .pcmFormatInt16, sampleRate: 16000, channels: 1, interleaved: true),
          let converter = AVAudioConverter(from: from, to: to) else { return finish("nodevice") }
    input.installTap(onBus: 0, bufferSize: 2048, format: from) { buffer, _ in
        let room = AVAudioFrameCount(Double(buffer.frameLength) * 16000 / from.sampleRate) + 64
        guard let out = AVAudioPCMBuffer(pcmFormat: to, frameCapacity: room) else { return }
        var given = false
        converter.convert(to: out, error: nil) { _, state in
            if given { state.pointee = .noDataNow; return nil }
            given = true; state.pointee = .haveData; return buffer
        }
        if out.frameLength > 0 { deliver("A", Data(bytes: out.int16ChannelData![0], count: Int(out.frameLength) * 2)) }
    }
    NotificationCenter.default.addObserver(forName: .AVAudioEngineConfigurationChange, object: engine, queue: .main) { _ in finish("changed") }
    do { try engine.start(); status("listening") } catch { finish("nodevice") }
}

let allowed = AVCaptureDevice.authorizationStatus(for: .audio)
if arguments.count > 2 && arguments[2] == "check" {  // reports the permission without asking and without listening
    finish(["notasked", "restricted", "denied", "allowed"][min(allowed.rawValue, 3)])
} else if allowed == .authorized {
    listen()
} else if allowed == .notDetermined {
    status("asking")
    NSApplication.shared.activate(ignoringOtherApps: true)
    AVCaptureDevice.requestAccess(for: .audio) { ok in DispatchQueue.main.async { ok ? listen() : finish("denied") } }
} else {
    finish("denied")
}
NSApplication.shared.setActivationPolicy(.accessory)
NSApplication.shared.run()
