import AppKit
import WebKit

// One child per service. Only the parent has access to the private socket pair.
let args = CommandLine.arguments
guard args.count >= 3, ["spotify","apple-music"].contains(args[1]) else { exit(2) }
let spotify = args[1] == "spotify"
let host = spotify ? "open.spotify.com" : "music.apple.com"
let service = spotify ? "Spotify" : "Apple Music"
let home = URL(string: spotify ? "https://open.spotify.com/collection/playlists" : "https://music.apple.com/")!
let folder = URL(fileURLWithPath: args[2], isDirectory: true)
let script = try String(contentsOf: folder.appendingPathComponent("favorite_dom.js"), encoding: .utf8)
    + "\n" + (try String(contentsOf: folder.appendingPathComponent(spotify ? "spotify.js" : "page.js"), encoding: .utf8))
let command = spotify ? "emberboxSpotifyCommand" : "emberboxAppleCommand"
let ephemeral = args.contains("--ephemeral")

func reply(_ id: String, _ result: Any = [:] as [String:Any], error: String = "") {
    let output: [String:Any] = ["id":id, "result":result, "error":error]
    guard JSONSerialization.isValidJSONObject(output),
          var bytes = try? JSONSerialization.data(withJSONObject:output), bytes.count < 2_000_000 else {
        reply(id, error:"INVALID_REPLY")
        return
    }
    bytes.append(10)
    FileHandle.standardOutput.write(bytes)
}

final class Player: NSObject, WKUIDelegate, WKNavigationDelegate, NSWindowDelegate {
    var windows = [ObjectIdentifier:NSWindow]()
    var main: WKWebView!
    var enabled = false
    var failed = false

    func start() {
        let config = WKWebViewConfiguration()
        config.defaultWebpagePreferences.preferredContentMode = .desktop
        config.preferences.inactiveSchedulingPolicy = .none
        // Spotify otherwise serves the mobile landing page to desktop WebKit.
        if spotify, let version = Bundle(path:"/Applications/Safari.app")?.object(forInfoDictionaryKey:"CFBundleShortVersionString") as? String {
            config.applicationNameForUserAgent = "Version/\(version) Safari/605.1.15"
        }
        let id = UUID(uuidString: spotify ? "09CA9FA3-301D-4778-B281-1070DD411010" : "64C49EFD-23F9-4C66-90A4-84374FB6EB44")!
        config.websiteDataStore = ephemeral ? .nonPersistent() : WKWebsiteDataStore(forIdentifier:id)
        main = makeWindow(config, popup:false)
        let login = URL(string:"https://accounts.spotify.com/login?continue=https%3A%2F%2Fopen.spotify.com%2F")!
        main.load(URLRequest(url:spotify && args.contains("--login") ? login : home))
        DispatchQueue.global().async {
            while let line = readLine() {
                guard let object = try? JSONSerialization.jsonObject(with: Data(line.utf8)) as? [String:Any] else { continue }
                DispatchQueue.main.async { self.receive(object) }
            }
            DispatchQueue.main.async { NSApp.terminate(nil) }
        }
    }

    func makeWindow(_ config: WKWebViewConfiguration, popup: Bool) -> WKWebView {
        let screen = NSScreen.screens.first { $0.frame.width > $0.frame.height } ?? NSScreen.screens[0]
        let frame = screen.visibleFrame
        let w = min(frame.width-36, popup ? 560 : 1120)
        let h = min(frame.height-56, 780)
        let rect = NSRect(x:frame.midX-w/2, y:frame.midY-h/2, width:w, height:h)
        let window = NSWindow(contentRect:rect,styleMask:[.titled,.closable,.resizable,.miniaturizable],
                              backing:.buffered,defer:false)
        window.title = "Ember · \(service)"
        window.isReleasedWhenClosed = false
        window.delegate = self
        let view = WKWebView(frame:NSRect(origin:.zero,size:rect.size),configuration:config)
        view.uiDelegate = self
        view.navigationDelegate = self
        view.allowsBackForwardNavigationGestures = true
        window.contentView = view
        windows[ObjectIdentifier(view)] = window
        if popup { present(window) }
        return view
    }

    func present(_ window: NSWindow) {
        window.makeKeyAndOrderFront(nil)
        NSApp.activate(ignoringOtherApps:true)
    }

    func windowShouldClose(_ sender:NSWindow) -> Bool {
        if sender.contentView === main { sender.orderOut(nil); return false }
        return true
    }
    func windowWillClose(_ notification:Notification) {
        if let view = (notification.object as? NSWindow)?.contentView {
            windows.removeValue(forKey:ObjectIdentifier(view))
        }
    }
    func webViewDidClose(_ view:WKWebView) {
        if view !== main { view.window?.close() }
    }
    func webView(_ view:WKWebView, createWebViewWith configuration:WKWebViewConfiguration,
                 for action:WKNavigationAction, windowFeatures:WKWindowFeatures) -> WKWebView? {
        guard windows.count < 5 else { return nil }
        return makeWindow(configuration,popup:true)
    }
    func webView(_ view:WKWebView, decidePolicyFor action:WKNavigationAction,
                 decisionHandler:@escaping (WKNavigationActionPolicy)->Void) {
        let url = action.request.url
        let allowed = url?.scheme == "https" || url?.absoluteString == "about:blank" || action.targetFrame?.isMainFrame == false
        decisionHandler(allowed ? .allow : .cancel)
    }
    func webView(_ view:WKWebView, didCommit navigation:WKNavigation!) {
        view.window?.title = "Ember · \(service) — " + (view.url?.host ?? "")
        if view === main { failed = false }
    }
    func webView(_ view:WKWebView, didFailProvisionalNavigation navigation:WKNavigation!, withError error:Error) {
        if view === main && (error as NSError).code != NSURLErrorCancelled {
            failed = true
            view.window?.title = "Ember · \(service) — Connection failed"
        }
    }
    func webViewWebContentProcessDidTerminate(_ view:WKWebView) {
        if view === main { failed = true }
    }
    func receive(_ request:[String:Any]) {
        guard let id = request["id"] as? String, let method = request["method"] as? String else { return }
        let params = request["params"] as? [String:Any] ?? [:]
        switch method {
        case "show":
            if failed {
                failed = false
                main.load(URLRequest(url:home))
            } else if params["reload"] as? Bool == true, main.url?.host == host, main.url?.scheme == "https" {
                main.reload()
            }
            present(windows[ObjectIdentifier(main)]!)
            reply(id); return
        case "login":
            if spotify && main.url?.host != "accounts.spotify.com" {
                main.load(URLRequest(url:URL(string:"https://accounts.spotify.com/login?continue=https%3A%2F%2Fopen.spotify.com%2F")!))
            }
            present(windows[ObjectIdentifier(main)]!)
            reply(id); return
        case "hide":
            main.window?.orderOut(nil); reply(id); return
        case "enable":
            enabled = params["enabled"] as? Bool ?? false
            if enabled { reply(id); return }
        case "volume","status","browse","search","tracks","artist","artistSection","release","transport","play","seek","favorite","credits": break
        default: reply(id,error:"UNSUPPORTED"); return
        }
        guard !failed else { reply(id,error:"LOAD_FAILED"); return }
        guard main.url?.scheme == "https", main.url?.host == host, main.url?.port == nil else {
            if method == "status" { reply(id,["ready":false,"authorized":false,"loading":main.url == nil || main.isLoading]) }
            else { reply(id,error:"NOT_READY") }
            return
        }
        // Never run the music adapter in a sign-in popup, iframe or other origin.
        let code = """
        if (location.origin !== expected) throw Error('origin');
        window.__emberboxPlaybackAllowed = allowed;
        \(script)
        const spotifyPage = expected === 'https://open.spotify.com';
        if (!spotifyPage && request.method === 'volume') {
            const music = window.MusicKit?.getInstance?.();
            const value = request.params.value;
            if (!music || !Number.isFinite(value) || value < 0 || value > 1)
                return {emberError:'NOT_READY'};
            music.volume = value;
            return {volume:music.volume};
        }
        if (request.method === 'enable') {
            window.__emberboxPlaybackIntent = {};
            document.querySelectorAll('audio,video').forEach(element => element.pause());
            if (!spotifyPage && window.MusicKit?.getInstance?.()?.isPlaying)
                await emberboxAppleCommand({method:'transport',params:{action:'pause'}});
            return {};
        }
        if (request.method === 'play' && !allowed) return {skipped:true};
        if (request.method === 'play' && !spotifyPage) {
            // Prevent a late queue response from starting after Pause or a source switch.
            request.params.recoveryDeadline = Date.now() + 40000;
        }
        let result;
        try {
            result = await \(command)(request);
        } catch (error) {
            const known = ['PREMIUM_REQUIRED','PLAYBACK_RESTRICTED','ADAPTER_UNAVAILABLE',
                           'REGION_UNAVAILABLE','TIMEOUT','SIGN_IN_REQUIRED','NOT_READY'];
            const code = error?.errorCode || error?.message;
            return {emberError:known.includes(code) ? code : 'COMMAND_FAILED'};
        }
        if (!spotifyPage && request.method === 'status') {
            const value = window.MusicKit?.getInstance?.()?.volume;
            if (Number.isFinite(value)) result.playerVolume = value;
        }
        // Background WebKit may defer nonessential resources indefinitely.
        // Confirm both the signed-in widget and a mounted music view.
        if (request.method === 'status' && expected === 'https://open.spotify.com') {
            const mounted = !!document.querySelector('main');
            result.loading = !mounted || (!result.authorized && !document.querySelector('[data-testid="login-button"]'));
            result.ready = mounted && !result.loading;
        }
        return result;
        """
        main.callAsyncJavaScript(code,arguments:["expected":"https://"+host,"allowed":enabled,"request":request],
                                 in:nil,in:.page) { result in
            switch result {
            case .success(let value):
                if let code = (value as? [String:Any])?["emberError"] as? String {
                    reply(id, error:code)
                } else {
                    reply(id,value)
                }
            case .failure: reply(id,error:"NOT_READY")
            }
        }
    }
}

let app = NSApplication.shared
app.setActivationPolicy(.accessory)
let menu = NSMenu()
let edit = NSMenu(title:"Edit")
for (name, action, key) in [("Cut","cut:","x"),("Copy","copy:","c"),("Paste","paste:","v"),("Select All","selectAll:","a")] {
    edit.addItem(withTitle:name,action:NSSelectorFromString(action),keyEquivalent:key)
}
let item = NSMenuItem()
item.submenu = edit
menu.addItem(item)
app.mainMenu = menu
let player = Player()
player.start()
app.run()
