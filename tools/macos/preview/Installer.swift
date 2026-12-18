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
    var selectedBrew: String?
    var brewPath: String? {
        let home = fm.homeDirectoryForCurrentUser.path
        let paths = (ProcessInfo.processInfo.environment["PATH"] ?? "").split(separator:":").map { String($0)+"/brew" }
        let candidates = [selectedBrew ?? "", "/opt/homebrew/bin/brew", home+"/homebrew/bin/brew",
                          home+"/.homebrew/bin/brew", "/usr/local/bin/brew", "/usr/local/Homebrew/bin/brew"] + paths
        return candidates.first { $0.hasPrefix("/") && fm.isExecutableFile(atPath:$0) }
    }
    var needsBrew: Bool { brewPath == nil }
    @objc func selectBrew() {
        let panel = NSOpenPanel()
        panel.canChooseDirectories = true
        panel.canChooseFiles = true
        panel.message = t("Choose Homebrew’s folder or bin/brew. Use ⌘⇧G to enter a path.",
                          "Выбери папку Homebrew или файл bin/brew. Ввести путь можно через ⌘⇧G.")
        guard panel.runModal() == .OK, let url = panel.url else { return }
        let options = [url, url.appendingPathComponent("bin/brew"), url.appendingPathComponent("brew")]
        guard let file = options.first(where: { $0.lastPathComponent == "brew" && !$0.hasDirectoryPath && fm.isExecutableFile(atPath:$0.path) }) else {
            info.stringValue = t("No executable brew found here.", "В этой папке не найден исполняемый файл brew.")
            return
        }
        selectedBrew = file.path
        refresh()
    }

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
        details.isHidden = false
        details.title = t("Locate Homebrew…","Выбрать Homebrew…")
        details.action = #selector(selectBrew)
        info.stringValue = needsBrew
          ? t("Ember will download the official Homebrew installer and missing packages. Approve Apple tools and Homebrew in the macOS dialogs.",
              "Ember скачает официальный установщик Homebrew и нужные пакеты. Подтверди установку инструментов Apple и Homebrew в системных окнах macOS.")
          : t("Ember will be installed in ~/Applications. Missing packages will be downloaded from Homebrew and PyPI. Allow several minutes and keep this window open.",
              "Ember появится в папке ~/Applications. Установщик загрузит недостающие пакеты из Homebrew и PyPI. Это займёт несколько минут. Оставь окно открытым.")
        button.title = needsBrew ? t("Install Homebrew & Ember","Установить Homebrew и Ember") : t("Install Ember","Установить Ember")
    }

    func applicationDidBecomeActive(_ notification:Notification) {
        if task == nil && !installed && details.action == #selector(selectBrew) { refresh() }
    }

    @objc func showLog() { NSWorkspace.shared.open(log) }
    @objc func run() {
        if installed { NSWorkspace.shared.open(target); NSApp.terminate(nil); return }
        if fm.fileExists(atPath:target.path) {
            NSWorkspace.shared.activateFileViewerSelecting([target])
            info.stringValue = t("This version already exists. Move it aside before reinstalling.", "Эта версия уже есть. Перед переустановкой перемести её из папки Applications.")
            return
        }
        let process = Process()
        process.executableURL = URL(fileURLWithPath:"/bin/bash")
        process.arguments = [resources.appendingPathComponent("setup.sh").path]
        let pipe = Pipe()
        var env = ProcessInfo.processInfo.environment
        env["EMBER_BREW"] = brewPath
        process.environment = env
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
            details.title = t("Show log","Открыть журнал")
            details.action = #selector(showLog)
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
                        if line.hasPrefix("STEP "), let n = Int(line.dropFirst(5)), (1...7).contains(n) {
                            DispatchQueue.main.async { self.step(n) }
                        }
                    }
                }
                try? file.close()
                process.waitUntilExit()
                DispatchQueue.main.async { self.finish(process.terminationStatus) }
            }
        } catch { info.stringValue = error.localizedDescription }
    }

    func step(_ n:Int) {
        if n == 5 {
            info.stringValue = t("Confirm Apple Command Line Tools in the system dialog. Waiting for installation…", "Подтверди установку инструментов Apple в системном окне. Ждём окончания установки…")
            button.title = t("Stop waiting", "Перестать ждать")
            button.action = #selector(stopWaiting)
            button.isEnabled = true
            return
        }
        button.action = #selector(run)
        button.isEnabled = false
        button.title = t("Installing…", "Установка…")
        if n == 6 {
            info.stringValue = t("Downloading and verifying Homebrew (159 MB)…", "Загружаем и проверяем Homebrew (159 МБ)…")
            return
        }
        if n == 7 {
            info.stringValue = t("Complete Homebrew setup in the macOS Installer and close its window. Ember will continue automatically.", "Установи Homebrew в системном окне macOS и нажми «Закрыть». Ember продолжит автоматически.")
            return
        }
        let steps = [t("Checking Homebrew packages","Проверяем пакеты Homebrew"),
                     t("Preparing the app","Готовим приложение"),
                     t("Installing Python packages","Устанавливаем пакеты Python"),
                     t("Checking graphics and audio","Проверяем графику и звук")]
        info.stringValue = "\(n) / 4    " + steps[n-1] + "…"
    }
    @objc func stopWaiting() {
        if let task = task, task.isRunning { task.terminate() }
    }
    func finish(_ status:Int32) {
        button.action = #selector(run)
        let ok = status == 0
        installed = ok
        task = nil
        progress.stopAnimation(nil)
        progress.isHidden = true
        button.isEnabled = true
        button.title = ok ? t("Open Ember","Открыть Ember") : t("Try again","Повторить")
        if (15...18).contains(status) || status == 9 {
            let failures = [
                t("Complete Apple tool installation and retry.", "Заверши установку инструментов Apple и повтори попытку."),
                t("Could not download Homebrew. Check the network and retry.", "Не удалось скачать Homebrew. Проверь интернет и повтори попытку."),
                t("Homebrew verification failed. Installation stopped.", "Пакет Homebrew не прошёл проверку. Установка остановлена."),
                t("Homebrew installation was not completed. Please retry.", "Установка Homebrew не завершена. Повтори попытку.")
            ]
            info.stringValue = failures[status == 9 ? 0 : Int(status)-15]
            return
        }
        if status == 13 || status == 14 {
            refresh()
            info.stringValue = status == 13
                ? t("This Homebrew uses Intel. Select an ARM installation.", "Найден Homebrew для Intel. Выбери установку для Apple Silicon.")
                : t("Cannot read the Homebrew prefix. Choose another brew.", "Не удалось определить путь Homebrew. Выбери другой файл brew.")
            return
        }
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
