import AppKit

let ru = Locale.preferredLanguages.first?.hasPrefix("ru") == true
func t(_ en: String, _ russian: String) -> String { ru ? russian : en }
let fm = FileManager.default
let target = fm.homeDirectoryForCurrentUser.appendingPathComponent("Applications/Ember 2.1 Mac Preview 1.app")
let resources = Bundle.main.resourceURL!
let log = fm.homeDirectoryForCurrentUser.appendingPathComponent("Library/Logs/Ember/install.log")

final class Installer: NSObject, NSApplicationDelegate, NSWindowDelegate {
    let window = NSWindow(contentRect: NSRect(x:0,y:0,width:580,height:554),
                          styleMask:[.titled,.closable,.miniaturizable],backing:.buffered,defer:false)
    let info = NSTextField(wrappingLabelWithString:"")
    let progress = NSProgressIndicator()
    let button = NSButton()
    let details = NSButton()
    var task: Process?
    var installed = false
    var needsBrew: Bool { !fm.isExecutableFile(atPath:"/opt/homebrew/bin/brew") }

    func applicationDidFinishLaunching(_ notification: Notification) {
        window.title = "Ember 2.1   ·   Mac Preview 1"
        window.delegate = self
        window.isReleasedWhenClosed = false
        let view = window.contentView!
        let art = NSImageView(frame:NSRect(x:0,y:228,width:580,height:326))
        art.image = NSImage(contentsOf:resources.appendingPathComponent("cover.png"))
        art.imageScaling = .scaleProportionallyUpOrDown
        view.addSubview(art)
        let heading = NSTextField(labelWithString:t("Ember for Apple Silicon","Ember для Apple Silicon"))
        heading.font = .systemFont(ofSize:22,weight:.semibold)
        heading.frame = NSRect(x:24,y:174,width:530,height:32)
        view.addSubview(heading)
        info.frame = NSRect(x:24,y:80,width:532,height:87)
        info.font = .systemFont(ofSize:14)
        info.isSelectable = true
        view.addSubview(info)
        progress.frame = NSRect(x:24,y:64,width:532,height:12)
        progress.isHidden = true
        view.addSubview(progress)
        button.bezelStyle = .rounded
        button.frame = NSRect(x:326,y:15,width:236,height:36)
        button.keyEquivalent = "\r"
        button.target = self
        button.action = #selector(run)
        view.addSubview(button)
        details.bezelStyle = .rounded
        details.frame = NSRect(x:15,y:15,width:195,height:36)
        details.title = t("Show log","Открыть журнал")
        details.target = self
        details.action = #selector(showLog)
        details.isHidden = true
        view.addSubview(details)
        refresh()
        if let screen = NSScreen.screens.first(where: { $0.frame.width > $0.frame.height }) {
            window.setFrameOrigin(NSPoint(x:screen.visibleFrame.midX-290,y:screen.visibleFrame.midY-290))
        } else { window.center() }
        window.makeKeyAndOrderFront(nil)
        NSApp.activate(ignoringOtherApps:true)
    }

    func refresh() {
        info.stringValue = needsBrew
          ? t("Install Homebrew from brew.sh first, then return here. Ember uses Homebrew for Python, GTK and audio tools.",
              "Установи Homebrew с сайта brew.sh и вернись сюда. Через Homebrew установятся Python, GTK и аудиокомпоненты.")
          : t("Ember will be installed in ~/Applications. Missing packages will be downloaded from Homebrew and PyPI. Allow several minutes and keep this window open.",
              "Ember появится в папке ~/Applications. Установщик загрузит недостающие пакеты из Homebrew и PyPI. Это займёт несколько минут. Оставь окно открытым.")
        button.title = needsBrew ? t("Open brew.sh","Открыть brew.sh") : t("Install Ember","Установить Ember")
    }

    func applicationDidBecomeActive(_ notification:Notification) {
        if task == nil && !installed && details.isHidden { refresh() }
    }

    @objc func showLog() { NSWorkspace.shared.open(log) }
    @objc func run() {
        if installed { NSWorkspace.shared.open(target); NSApp.terminate(nil); return }
        if needsBrew { NSWorkspace.shared.open(URL(string:"https://brew.sh/")!); return }
        if fm.fileExists(atPath:target.path) {
            NSWorkspace.shared.activateFileViewerSelecting([target])
            info.stringValue = t("This version already exists. Move it aside before reinstalling.", "Эта версия уже есть. Перед переустановкой перемести её из папки Applications.")
            return
        }
        let process = Process()
        process.executableURL = URL(fileURLWithPath:"/bin/bash")
        process.arguments = [resources.appendingPathComponent("setup.sh").path]
        let pipe = Pipe()
        process.standardOutput = pipe
        process.standardError = pipe
        process.standardInput = FileHandle.nullDevice
        do {
            try fm.createDirectory(at:log.deletingLastPathComponent(),withIntermediateDirectories:true)
            try Data().write(to:log,options:.atomic)
            let file = try FileHandle(forWritingTo:log)
            try process.run()
            task = process
            button.isEnabled = false
            details.isHidden = false
            progress.isHidden = false
            progress.startAnimation(nil)
            step(1)
            DispatchQueue.global().async {
                var pending = ""
                while true {
                    let data = pipe.fileHandleForReading.availableData
                    if data.isEmpty { break }
                    try? file.write(contentsOf:data)
                    pending += String(decoding:data,as:UTF8.self)
                    while let end = pending.firstIndex(of:"\n") {
                        let line = String(pending[..<end])
                        pending.removeSubrange(...end)
                        if line.hasPrefix("STEP "), let n = Int(line.dropFirst(5)), (1...4).contains(n) {
                            DispatchQueue.main.async { self.step(n) }
                        }
                    }
                }
                try? file.close()
                process.waitUntilExit()
                DispatchQueue.main.async { self.finish(process.terminationStatus == 0) }
            }
        } catch { info.stringValue = error.localizedDescription }
    }

    func step(_ n:Int) {
        let steps = [t("Checking Homebrew packages","Проверяем пакеты Homebrew"),
                     t("Preparing the app","Готовим приложение"),
                     t("Installing Python packages","Устанавливаем пакеты Python"),
                     t("Checking graphics and audio","Проверяем графику и звук")]
        info.stringValue = "\(n) / 4    " + steps[n-1] + "…"
    }
    func finish(_ ok:Bool) {
        installed = ok
        task = nil
        progress.stopAnimation(nil)
        progress.isHidden = true
        button.isEnabled = true
        button.title = ok ? t("Open Ember","Открыть Ember") : t("Try again","Повторить")
        info.stringValue = ok ? t("Ready. You can eject the disk image and open Ember from ~/Applications.",
                                  "Готово. Образ диска можно извлечь. Ember находится в папке ~/Applications.")
                              : t("Installation failed. Check your internet connection and the log, then retry.",
                                  "Установка не завершена. Проверь подключение к интернету и журнал, затем повтори попытку.")
    }
    func windowShouldClose(_ sender:NSWindow) -> Bool { task == nil }
    func applicationShouldTerminate(_ sender:NSApplication) -> NSApplication.TerminateReply { task == nil ? .terminateNow : .terminateCancel }
    func applicationShouldTerminateAfterLastWindowClosed(_ sender:NSApplication) -> Bool { true }
}
let app = NSApplication.shared
let installer = Installer()
app.setActivationPolicy(.regular)
app.delegate = installer
app.run()
