import Cocoa
import WebKit

// Runs the actual window/runtime. Only the native Save dialog is automated.
final class NativeTest: App {
    let output = URL(fileURLWithPath: ProcessInfo.processInfo.environment["TERAMINA_TEST_OUTPUT"]!)
    var checkTimer: Timer?
    var phase = 0
    var elapsed = 0
    var cancelNext = false

    override func applicationDidFinishLaunching(_ notification: Notification) {
        super.applicationDidFinishLaunching(notification)
        checkTimer = Timer.scheduledTimer(withTimeInterval: 1, repeats: true) { _ in self.check() }
    }

    override func chooseDownloadDestination(_ filename: String, completion: @escaping (URL?) -> Void) {
        completion(cancelNext ? nil : output.appendingPathComponent("export.json"))
    }

    override func fail(_ message: String) { finish("FAIL: " + message) }
    override func showDownloadError(_ error: Error) { finish("FAIL: " + error.localizedDescription) }

    func finish(_ result: String) {
        checkTimer?.invalidate()
        try? result.write(to: output.appendingPathComponent("result.txt"), atomically: true, encoding: .utf8)
        NSApp.terminate(nil)
    }

    func export(_ value: Int) {
        cancelNext = value == 3
        web.evaluateJavaScript("""
        (() => {
          const url = URL.createObjectURL(new Blob([JSON.stringify({test: \(value)})], {type: 'application/json'}));
          const link = document.createElement('a'); link.href = url; link.download = 'export.json';
          link.click(); URL.revokeObjectURL(url);
        })()
        """) { _, error in if let error = error { self.showDownloadError(error) } }
    }

    func check() {
        elapsed += 1
        if elapsed > 90 { finish("FAIL: timed out in phase \(phase)"); return }
        if phase == 0 {
            web.evaluateJavaScript("document.body.innerText") { result, error in
                guard let text = result as? String, text.contains("Research"), text.contains("Excel") else { return }
                guard self.phase == 0 else { return }
                self.phase = 1
                try? text.write(to: self.output.appendingPathComponent("workspace.txt"), atomically: true, encoding: .utf8)
                self.web.takeSnapshot(with: nil) { image, _ in
                    if let tiff = image?.tiffRepresentation,
                       let bitmap = NSBitmapImageRep(data: tiff),
                       let png = bitmap.representation(using: .png, properties: [:]) {
                        try? png.write(to: self.output.appendingPathComponent("workspace.png"))
                    }
                }
                self.export(1)
            }
        } else if phase == 1 || phase == 2 {
            guard let bytes = try? Data(contentsOf: output.appendingPathComponent("export.json")),
                  let object = try? JSONSerialization.jsonObject(with: bytes) as? [String: Int],
                  object["test"] == phase else { return }
            phase += 1
            export(phase)
        } else if phase == 3 {
            // Let the cancelled download callback finish before asserting cleanup.
            phase = 4
        } else {
            let bytes = try? Data(contentsOf: output.appendingPathComponent("export.json"))
            let object = bytes.flatMap { try? JSONSerialization.jsonObject(with: $0) as? [String: Int] }
            let files = (try? FileManager.default.contentsOfDirectory(atPath: output.path)) ?? []
            finish(object?["test"] == 2 && !files.contains(where: { $0.hasPrefix(".teramina-") })
                   ? "PASS: workspace rendered; Blob export saved; existing file replaced; cancel preserved file; staging cleaned"
                   : "FAIL: cancelled export changed the destination or left staging files")
        }
    }
}

let app = NSApplication.shared
let delegate = NativeTest()
app.delegate = delegate
app.setActivationPolicy(.regular)
app.run()
