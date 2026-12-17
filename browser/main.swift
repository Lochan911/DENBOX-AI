// DENBOX Browser: a plain WebKit window that the DENBOX agent can read and use, and that the owner can always take over.
// It takes one JSON request per line on stdin and answers on stdout. The rules about what the agent may do are in browse.py;
// this program adds the ones only a browser can keep: https only, no private addresses, no leaving the allowed sites.
import AppKit
import WebKit
import UniformTypeIdentifiers

signal(SIGPIPE, SIG_IGN)
let test = ProcessInfo.processInfo.environment["DENBOX_BROWSER_TEST"]   // a folder: local pages are allowed and panels answer themselves
func emit(_ v: [String: Any]) {
    guard let d = try? JSONSerialization.data(withJSONObject: v) else { return }
    FileHandle.standardOutput.write(d + Data([10]))
}
func sameSite(_ a: String, _ b: String) -> Bool {
    let x = a.hasPrefix("www.") ? String(a.dropFirst(4)) : a, y = b.hasPrefix("www.") ? String(b.dropFirst(4)) : b
    return x == y || x.hasSuffix("." + y) || y.hasSuffix("." + x)
}

final class Browser: NSObject, NSApplicationDelegate, NSWindowDelegate, WKNavigationDelegate, WKUIDelegate, WKDownloadDelegate, NSTextFieldDelegate {
    var window: NSWindow!, view: WKWebView!, field = NSTextField(), bar = NSTextField(labelWithString: ""), stopper = NSButton()
    let world = WKContentWorld.world(name: "denbox")
    let script = try! String(contentsOf: Bundle.main.url(forResource: "page", withExtension: "js")!, encoding: .utf8)
    var allowed: [String] = [], working = false, touched = Date.distantPast, blocked = "", notes: [String] = [], failed = "", ready = false, waiting: [[String: Any]] = []
    var saving: [ObjectIdentifier: URL] = [:]

    func applicationDidFinishLaunching(_ n: Notification) {
        let c = WKWebViewConfiguration(); c.websiteDataStore = .nonPersistent(); c.preferences.javaScriptCanOpenWindowsAutomatically = false
        view = WKWebView(frame: .zero, configuration: c); view.navigationDelegate = self; view.uiDelegate = self; view.allowsBackForwardNavigationGestures = true
        window = NSWindow(contentRect: NSRect(x: 0, y: 0, width: 1080, height: 780), styleMask: [.titled, .closable, .miniaturizable, .resizable], backing: .buffered, defer: false)
        window.title = "DENBOX Browser"; window.delegate = self; window.minSize = NSSize(width: 560, height: 400); window.isReleasedWhenClosed = false
        func button(_ symbol: String, _ label: String, _ action: Selector) -> NSButton {
            let b = NSButton(image: NSImage(systemSymbolName: symbol, accessibilityDescription: label)!, target: self, action: action); b.bezelStyle = .texturedRounded; b.toolTip = label; return b
        }
        field.placeholderString = "https address"; field.delegate = self; field.target = self; field.action = #selector(go); field.setAccessibilityLabel("Address"); field.lineBreakMode = .byTruncatingTail
        stopper = NSButton(title: "Stop Agent", target: self, action: #selector(stopAgent)); stopper.bezelStyle = .rounded; stopper.bezelColor = .systemRed; stopper.isHidden = true
        let top = NSStackView(views: [button("chevron.left", "Back", #selector(back)), button("chevron.right", "Forward", #selector(forward)), button("arrow.clockwise", "Reload", #selector(reload)), field, stopper])
        top.edgeInsets = NSEdgeInsets(top: 8, left: 10, bottom: 8, right: 10); field.setContentHuggingPriority(.init(1), for: .horizontal)
        bar.alignment = .center; bar.backgroundColor = .controlAccentColor; bar.textColor = .white; bar.drawsBackground = true; bar.isHidden = true; bar.font = .systemFont(ofSize: 12, weight: .medium); bar.lineBreakMode = .byTruncatingTail
        bar.setContentCompressionResistancePriority(.init(1), for: .horizontal)
        let all = NSStackView(views: [top, bar, view]); all.orientation = .vertical; all.spacing = 0; all.alignment = .leading
        for v in [top, bar, view!] { v.widthAnchor.constraint(equalTo: all.widthAnchor).isActive = true }
        view.setContentHuggingPriority(.init(1), for: .vertical); window.contentView = all; menus()
        // Only real mouse and key presses in this window count as the owner acting.
        NSEvent.addLocalMonitorForEvents(matching: [.leftMouseDown, .keyDown]) { e in if e.window === self.window { self.touched = Date() }; return e }
        if test != nil { window.orderBack(nil) } else { window.center(); window.orderFront(nil) }
        var rules = [#"^https?://127\."#, #"^https?://0\."#, #"^https?://10\."#, #"^https?://192\.168\."#, #"^https?://169\.254\."#, #"^https?://172\.1[6-9]\."#, #"^https?://172\.2[0-9]\."#, #"^https?://172\.3[01]\."#, #"^https?://\["#, #"^https?://localhost[:/]"#, #"^https?://[^/]*\.local[:/]"#, #"^wss?://127\."#, #"^wss?://localhost[:/]"#]
        if test != nil { rules = [#"^https?://blocked\.invalid"#] }
        let json = String(data: try! JSONSerialization.data(withJSONObject: rules.map { ["trigger": ["url-filter": $0], "action": ["type": "block"]] }), encoding: .utf8)!
        WKContentRuleListStore.default().compileContentRuleList(forIdentifier: "private", encodedContentRuleList: json) { list, e in
            guard let list else { emit(["event": "broken", "why": "The page rules could not be loaded."]); exit(4) }
            self.view.configuration.userContentController.add(list); self.ready = true
            let q = self.waiting; self.waiting = []; for r in q { self.take(r) }
        }
    }
    func menus() {
        let main = NSMenu()
        func add(_ title: String, _ items: [(String, Selector, String, AnyObject?)]) {
            let m = NSMenu(title: title); for (n, s, k, t) in items { let i = m.addItem(withTitle: n, action: s, keyEquivalent: k); i.target = t }
            let i = NSMenuItem(); i.submenu = m; main.addItem(i)
        }
        add("DENBOX Browser", [("Stop Agent", #selector(stopAgent), ".", self), ("Close Window", #selector(NSWindow.performClose(_:)), "w", nil), ("Quit", #selector(NSApplication.terminate(_:)), "q", nil)])
        add("Edit", [("Undo", Selector(("undo:")), "z", nil), ("Cut", #selector(NSText.cut(_:)), "x", nil), ("Copy", #selector(NSText.copy(_:)), "c", nil), ("Paste", #selector(NSText.paste(_:)), "v", nil), ("Select All", #selector(NSText.selectAll(_:)), "a", nil)])
        NSApp.mainMenu = main
    }
    @objc func back() { touched = Date(); view.goBack() }
    @objc func forward() { touched = Date(); view.goForward() }
    @objc func reload() { touched = Date(); view.reload() }
    @objc func stopAgent() { emit(["event": "stop"]) }
    @objc func go() {
        touched = Date(); var t = field.stringValue.trimmingCharacters(in: .whitespaces); if t.isEmpty { return }
        if !t.contains("://") { t = "https://" + t }
        if let u = URL(string: t) { view.load(URLRequest(url: u)) }; window.makeFirstResponder(view)
    }
    func windowWillClose(_ n: Notification) { emit(["event": "closed"]); exit(0) }
    func applicationShouldTerminateAfterLastWindowClosed(_ a: NSApplication) -> Bool { true }

    // ---- where pages may go
    func plain(_ u: URL) -> Bool {
        if test != nil, u.scheme == "http", ["127.0.0.1", "localhost"].contains(u.host ?? "") { return true }
        guard u.scheme == "https", let h = u.host?.lowercased(), u.user == nil, u.port == nil || u.port == 443 else { return false }
        return h.contains(".") && h.range(of: #"^[0-9.]+$|:|\.(local|localhost|internal|lan|home|arpa|onion)$"#, options: .regularExpression) == nil
    }
    func webView(_ v: WKWebView, decidePolicyFor a: WKNavigationAction, decisionHandler: @escaping (WKNavigationActionPolicy) -> Void) {
        guard let u = a.request.url else { return decisionHandler(.cancel) }
        if let f = a.targetFrame, !f.isMainFrame { return decisionHandler(["https", "about", "data", "blob"].contains(u.scheme ?? "") || plain(u) ? .allow : .cancel) }
        if u.absoluteString == "about:blank" { return decisionHandler(.allow) }
        guard plain(u) else { blocked = u.scheme == "http" ? "an unprotected http page" : "an address that is not a public https page"; return decisionHandler(.cancel) }
        let owner = !working && Date().timeIntervalSince(touched) < 5, host = u.host!.lowercased()
        if !owner && !allowed.contains(where: { sameSite($0, host) }) { blocked = host; return decisionHandler(.cancel) }
        if a.targetFrame == nil { decisionHandler(.cancel); view.load(a.request); return }
        decisionHandler(a.shouldPerformDownload ? .download : .allow)
    }
    func webView(_ v: WKWebView, decidePolicyFor r: WKNavigationResponse, decisionHandler: @escaping (WKNavigationResponsePolicy) -> Void) {
        let h = (r.response as? HTTPURLResponse)?.value(forHTTPHeaderField: "Content-Disposition") ?? ""
        decisionHandler(r.isForMainFrame && (!r.canShowMIMEType || h.lowercased().hasPrefix("attachment")) ? .download : .allow)
    }
    func webView(_ v: WKWebView, didCommit n: WKNavigation!) { failed = ""; field.stringValue = v.url?.absoluteString ?? "" }
    func webView(_ v: WKWebView, didFinish n: WKNavigation!) { field.stringValue = v.url?.absoluteString ?? ""; window.title = (v.title ?? "").isEmpty ? "DENBOX Browser" : v.title! }
    func fail(_ e: Error) { let e = e as NSError; if e.code != NSURLErrorCancelled && e.code != 102 { failed = e.localizedDescription } }
    func webView(_ v: WKWebView, didFail n: WKNavigation!, withError e: Error) { fail(e) }
    func webView(_ v: WKWebView, didFailProvisionalNavigation n: WKNavigation!, withError e: Error) { fail(e) }
    func webViewWebContentProcessDidTerminate(_ v: WKWebView) { failed = "The page crashed." }

    // ---- what pages may ask for
    func webView(_ v: WKWebView, createWebViewWith c: WKWebViewConfiguration, for a: WKNavigationAction, windowFeatures f: WKWindowFeatures) -> WKWebView? { if a.targetFrame == nil { v.load(a.request) }; return nil }
    func webView(_ v: WKWebView, requestMediaCapturePermissionFor o: WKSecurityOrigin, initiatedByFrame f: WKFrameInfo, type: WKMediaCaptureType, decisionHandler: @escaping (WKPermissionDecision) -> Void) { notes.append("The page asked for the camera or microphone and was refused."); decisionHandler(.deny) }
    func say(_ text: String, _ f: WKFrameInfo, _ buttons: [String], _ done: @escaping (Bool) -> Void) {
        // While the agent works, a question from the page is answered no and reported. The owner can repeat the step by hand.
        if working || test != nil { notes.append("The page showed a message: “\(text.prefix(300))”" + (buttons.count > 1 ? " It was answered with Cancel." : "")); return done(false) }
        let a = NSAlert(); a.messageText = "Message from \(f.securityOrigin.host)"; a.informativeText = String(text.prefix(2000)); for b in buttons { a.addButton(withTitle: b) }
        a.beginSheetModal(for: window) { done($0 == .alertFirstButtonReturn) }
    }
    func webView(_ v: WKWebView, runJavaScriptAlertPanelWithMessage m: String, initiatedByFrame f: WKFrameInfo, completionHandler: @escaping () -> Void) { say(m, f, ["OK"]) { _ in completionHandler() } }
    func webView(_ v: WKWebView, runJavaScriptConfirmPanelWithMessage m: String, initiatedByFrame f: WKFrameInfo, completionHandler: @escaping (Bool) -> Void) { say(m, f, ["OK", "Cancel"], completionHandler) }
    func webView(_ v: WKWebView, runJavaScriptTextInputPanelWithPrompt m: String, defaultText d: String?, initiatedByFrame f: WKFrameInfo, completionHandler: @escaping (String?) -> Void) { notes.append("The page asked for typed input and got none."); completionHandler(nil) }
    func webView(_ v: WKWebView, runOpenPanelWith p: WKOpenPanelParameters, initiatedByFrame f: WKFrameInfo, completionHandler: @escaping ([URL]?) -> Void) {
        let o = NSOpenPanel(); o.allowsMultipleSelection = p.allowsMultipleSelection; o.canChooseDirectories = p.allowsDirectories; o.message = "Choose a file to give to \(f.securityOrigin.host)"
        o.beginSheetModal(for: window) { completionHandler($0 == .OK ? o.urls : nil) }
    }

    // ---- downloads: always the owner's choice, never opened, marked as coming from the internet
    func webView(_ v: WKWebView, navigationAction a: WKNavigationAction, didBecome d: WKDownload) { d.delegate = self }
    func webView(_ v: WKWebView, navigationResponse r: WKNavigationResponse, didBecome d: WKDownload) { d.delegate = self }
    func download(_ d: WKDownload, decideDestinationUsing r: URLResponse, suggestedFilename name: String, completionHandler: @escaping (URL?) -> Void) {
        func use(_ u: URL?) {
            guard let u else { notes.append("The owner did not save the file “\(name)”."); return completionHandler(nil) }
            saving[ObjectIdentifier(d)] = u; try? FileManager.default.removeItem(at: u); completionHandler(u)
        }
        if let test { return use(URL(fileURLWithPath: test).appendingPathComponent(name)) }
        notes.append("The owner was asked where to save the file “\(name)”.")
        let s = NSSavePanel(); s.nameFieldStringValue = name; s.message = "Save this file from \(r.url?.host ?? "the page")? It will not be opened."; s.prompt = "Save"; NSApp.activate(ignoringOtherApps: true)
        s.beginSheetModal(for: window) { use($0 == .OK ? s.url : nil) }
    }
    func downloadDidFinish(_ d: WKDownload) {
        guard var u = saving.removeValue(forKey: ObjectIdentifier(d)) else { return }
        var v = URLResourceValues(); v.quarantineProperties = ["LSQuarantineAgentName": "DENBOX Browser", "LSQuarantineType": "LSQuarantineTypeWebDownload"]; try? u.setResourceValues(v)
        notes.append("Saved the file “\(u.lastPathComponent)”.")
    }
    func download(_ d: WKDownload, didFailWithError e: Error, resumeData: Data?) { saving.removeValue(forKey: ObjectIdentifier(d)); notes.append("A download did not finish.") }

    // ---- requests
    func state(_ more: [String: Any] = [:]) -> [String: Any] {
        defer { blocked = ""; notes = [] }
        return ["url": view.url?.absoluteString ?? "", "title": String((view.title ?? "").prefix(200)), "blocked": blocked, "notes": notes, "failed": failed].merging(more) { $1 }
    }
    func settle(_ least: Double, _ done: @escaping () -> Void) {
        let began = Date()
        func look() { let t = Date().timeIntervalSince(began); if t > 25 || t > least && !view.isLoading { done() } else { DispatchQueue.main.asyncAfter(deadline: .now() + 0.1, execute: look) } }
        look()
    }
    func js(_ args: [String: Any], _ done: @escaping ([String: Any]) -> Void) {
        let a = ["op": "", "ref": 0, "value": "", "expect": ""].merging(args) { $1 }
        view.callAsyncJavaScript(script, arguments: a, in: nil, in: world) { r in
            switch r { case .success(let v): done(v as? [String: Any] ?? [:]); case .failure: done(["left": true]) }   // the page changed under the script
        }
    }
    func take(_ q: [String: Any]) {
        guard ready else { waiting.append(q); return }
        let id = q["id"] ?? 0, op = q["op"] as? String ?? "", reply = { (v: [String: Any]) in self.working = false; emit(v.merging(["id": id]) { $1 }) }
        if let a = q["allow"] as? [String] { allowed = a }
        switch op {
        case "open":
            working = true; failed = ""; view.load(URLRequest(url: URL(string: q["url"] as? String ?? "about:blank")!)); settle(0.8) { reply(self.state()) }
        case "back":
            working = true; failed = ""; let can = view.canGoBack; view.goBack(); settle(0.8) { reply(self.state(["can": can])) }
        case "read", "describe": js(q.filter { $0.key != "id" && $0.key != "allow" }) { reply(self.state($0)) }
        case "click", "enter", "fill":
            working = true; js(q.filter { $0.key != "id" && $0.key != "allow" }) { r in self.settle(op == "fill" ? 0.3 : 1) { reply(self.state(r)) } }
        case "shot":
            view.takeSnapshot(with: nil) { image, _ in
                let png = image?.tiffRepresentation.flatMap { NSBitmapImageRep(data: $0) }?.representation(using: .png, properties: [:])
                try? png?.write(to: URL(fileURLWithPath: q["path"] as? String ?? "/dev/null")); reply(self.state(["ok": png != nil]))
            }
        case "busy":
            let t = q["text"] as? String ?? ""; bar.stringValue = t; bar.isHidden = t.isEmpty; stopper.isHidden = t.isEmpty; reply([:])
        case "front": NSApp.activate(ignoringOtherApps: true); window.makeKeyAndOrderFront(nil); reply([:])
        case "test" where test != nil:   // what the owner would do by hand
            touched = Date(); view.load(URLRequest(url: URL(string: q["url"] as! String)!)); settle(0.8) { reply(self.state()) }
        default: reply(["unknown": op])
        }
    }
}

let app = NSApplication.shared, browser = Browser()
app.delegate = browser; app.setActivationPolicy(test != nil ? .accessory : .regular)
Thread.detachNewThread {
    while let line = readLine() { if let v = try? JSONSerialization.jsonObject(with: Data(line.utf8)) as? [String: Any] { DispatchQueue.main.async { browser.take(v) } } }
    exit(0)   // DENBOX has quit
}
app.run()
