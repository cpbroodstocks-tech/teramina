import Cocoa
import WebKit

class App: NSObject, NSApplicationDelegate, WKNavigationDelegate, WKUIDelegate, WKDownloadDelegate {
    var window: NSWindow!
    var web: WKWebView!
    var runtime: Process!
    var timer: Timer?
    var stopping = false
    var downloads: [WKDownload: (temporary: URL, destination: URL)] = [:]
    let data = FileManager.default.homeDirectoryForCurrentUser.appendingPathComponent("Library/Application Support/Teramina")

    func applicationDidFinishLaunching(_ notification: Notification) {
        let menu = NSMenu()
        let item = NSMenuItem()
        menu.addItem(item)
        let appMenu = NSMenu()
        appMenu.addItem(withTitle: "Quit Teramina", action: #selector(NSApplication.terminate(_:)), keyEquivalent: "q")
        item.submenu = appMenu
        let edit = NSMenuItem()
        menu.addItem(edit)
        edit.submenu = NSMenu(title: "Edit")
        for (title, action, key) in [("Cut", "cut:", "x"), ("Copy", "copy:", "c"), ("Paste", "paste:", "v"), ("Select All", "selectAll:", "a")] {
            edit.submenu!.addItem(withTitle: title, action: Selector(action), keyEquivalent: key)
        }
        NSApp.mainMenu = menu
        window = NSWindow(contentRect: NSRect(x: 0, y: 0, width: 1280, height: 850),
                          styleMask: [.titled, .closable, .miniaturizable, .resizable], backing: .buffered, defer: false)
        window.title = "Teramina — Local Research"
        web = WKWebView()
        web.navigationDelegate = self
        web.uiDelegate = self
        window.contentView = web
        window.center()
        window.makeKeyAndOrderFront(nil)
        NSApp.activate(ignoringOtherApps: true)
        web.loadHTMLString("<body style='font:20px system-ui;padding:60px'>Starting Teramina on this Mac…</body>", baseURL: nil)
        do {
            let configURL = Bundle.main.resourceURL!.appendingPathComponent("paths.json")
            let config = try JSONSerialization.jsonObject(with: Data(contentsOf: configURL)) as! [String: String]
            try FileManager.default.createDirectory(at: data, withIntermediateDirectories: true)
            let logURL = data.appendingPathComponent("launcher.log")
            if !FileManager.default.fileExists(atPath: logURL.path) {
                FileManager.default.createFile(atPath: logURL.path, contents: nil)
            }
            let log = try FileHandle(forWritingTo: logURL)
            log.seekToEndOfFile()
            runtime = Process()
            func resourcePath(_ value: String) -> URL {
                value.hasPrefix("/") ? URL(fileURLWithPath: value) : Bundle.main.resourceURL!.appendingPathComponent(value)
            }
            runtime.executableURL = resourcePath(config["python"]!)
            runtime.arguments = [resourcePath(config["runtime"]!).path]
            runtime.standardOutput = log
            runtime.standardError = log
            runtime.terminationHandler = { _ in
                DispatchQueue.main.async {
                    if !self.stopping { self.fail("A local service stopped. See launcher.log and service logs in \(self.data.path).") }
                }
            }
            try runtime.run()
            timer = Timer.scheduledTimer(withTimeInterval: 0.5, repeats: true) { _ in self.loadWhenReady() }
        } catch { fail(error.localizedDescription) }
    }

    func loadWhenReady() {
        guard let bytes = try? Data(contentsOf: data.appendingPathComponent("ready.json")),
              let tokens = try? JSONSerialization.jsonObject(with: bytes) as? [String: String],
              tokens["pid"] == String(runtime.processIdentifier),
              let access = tokens["token"], let refresh = tokens["refresh_token"] else { return }
        timer?.invalidate()
        let source = """
        if (location.origin === 'http://127.0.0.1:15173' && !sessionStorage.getItem('desktop-session')) {
          localStorage.setItem('authentication', JSON.stringify('\(access)'));
          localStorage.setItem('refresh_token', JSON.stringify('\(refresh)'));
          sessionStorage.setItem('desktop-session', '1');
        }
        """
        web.configuration.userContentController.addUserScript(WKUserScript(source: source, injectionTime: .atDocumentStart, forMainFrameOnly: true))
        web.load(URLRequest(url: URL(string: "http://127.0.0.1:15173/dashboard/research")!))
    }

    func fail(_ message: String) {
        timer?.invalidate()
        let alert = NSAlert()
        alert.messageText = "Teramina could not run"
        alert.informativeText = message
        alert.runModal()
        NSApp.terminate(nil)
    }

    func webView(_ webView: WKWebView, decidePolicyFor action: WKNavigationAction, decisionHandler: @escaping (WKNavigationActionPolicy) -> Void) {
        guard let url = action.request.url else { decisionHandler(.cancel); return }
        let local = url.scheme == "http" && url.host == "127.0.0.1" && url.port == 15173
        let localBlob = url.absoluteString.hasPrefix("blob:http://127.0.0.1:15173/")
        if (local || localBlob) && action.shouldPerformDownload {
            decisionHandler(.download)
        } else if url.absoluteString == "about:blank" || local {
            decisionHandler(.allow)
        } else {
            if ["https", "http", "mailto"].contains(url.scheme ?? "") { NSWorkspace.shared.open(url) }
            decisionHandler(.cancel)
        }
    }

    func webView(_ webView: WKWebView, decidePolicyFor response: WKNavigationResponse, decisionHandler: @escaping (WKNavigationResponsePolicy) -> Void) {
        decisionHandler(response.canShowMIMEType ? .allow : .download)
    }

    func webView(_ webView: WKWebView, navigationAction: WKNavigationAction, didBecome download: WKDownload) {
        download.delegate = self
    }

    func webView(_ webView: WKWebView, navigationResponse: WKNavigationResponse, didBecome download: WKDownload) {
        download.delegate = self
    }

    func chooseDownloadDestination(_ filename: String, completion: @escaping (URL?) -> Void) {
        let panel = NSSavePanel()
        panel.nameFieldStringValue = (filename as NSString).lastPathComponent
        panel.directoryURL = FileManager.default.urls(for: .downloadsDirectory, in: .userDomainMask).first
        panel.beginSheetModal(for: window) { result in completion(result == .OK ? panel.url : nil) }
    }

    func download(_ download: WKDownload, decideDestinationUsing response: URLResponse, suggestedFilename: String, completionHandler: @escaping (URL?) -> Void) {
        chooseDownloadDestination(suggestedFilename) { destination in
            guard let destination = destination else { completionHandler(nil); return }
            // WebKit requires a nonexistent file. Stage it beside the chosen destination
            // so cancelling/failing never destroys an existing export.
            let temporary = destination.deletingLastPathComponent().appendingPathComponent(".teramina-\(UUID().uuidString)")
            self.downloads[download] = (temporary, destination)
            completionHandler(temporary)
        }
    }

    func downloadDidFinish(_ download: WKDownload) {
        guard let paths = downloads.removeValue(forKey: download) else { return }
        do {
            if FileManager.default.fileExists(atPath: paths.destination.path) {
                _ = try FileManager.default.replaceItemAt(paths.destination, withItemAt: paths.temporary)
            } else {
                try FileManager.default.moveItem(at: paths.temporary, to: paths.destination)
            }
        } catch {
            try? FileManager.default.removeItem(at: paths.temporary)
            showDownloadError(error)
        }
    }

    func download(_ download: WKDownload, didFailWithError error: Error, resumeData: Data?) {
        if let paths = downloads.removeValue(forKey: download) {
            try? FileManager.default.removeItem(at: paths.temporary)
            showDownloadError(error)
        }
    }

    func showDownloadError(_ error: Error) {
        let alert = NSAlert()
        alert.messageText = "The file could not be saved"
        alert.informativeText = error.localizedDescription
        alert.beginSheetModal(for: window)
    }

    func webView(_ webView: WKWebView, runOpenPanelWith parameters: WKOpenPanelParameters, initiatedByFrame frame: WKFrameInfo, completionHandler: @escaping ([URL]?) -> Void) {
        let panel = NSOpenPanel()
        panel.allowsMultipleSelection = parameters.allowsMultipleSelection
        panel.beginSheetModal(for: window) { result in completionHandler(result == .OK ? panel.urls : nil) }
    }

    func applicationShouldTerminateAfterLastWindowClosed(_ sender: NSApplication) -> Bool { true }
    func applicationWillTerminate(_ notification: Notification) {
        stopping = true
        timer?.invalidate()
        for (download, paths) in downloads {
            download.cancel { _ in }
            try? FileManager.default.removeItem(at: paths.temporary)
        }
        if runtime?.isRunning == true { runtime.terminate(); runtime.waitUntilExit() }
    }
}

