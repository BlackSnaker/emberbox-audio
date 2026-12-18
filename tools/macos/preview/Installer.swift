import AppKit

let ru = Locale.preferredLanguages.first?.hasPrefix("ru") == true
func t(_ en: String, _ russian: String) -> String { ru ? russian : en }
let fm = FileManager.default
let target = fm.homeDirectoryForCurrentUser.appendingPathComponent("Applications/Ember 2.1 Mac Preview 1.app")
let resources = Bundle.main.resourceURL!
let log = fm.homeDirectoryForCurrentUser.appendingPathComponent("Library/Logs/Ember/install.log")

struct InstallStatus {
    var stage = 1
    var component = ""
    var hint = ""
    var last = ProcessInfo.processInfo.systemUptime
    var start: Double?
    var bytes = 0.0, total = 0.0, rate = 0.0
    var fraction: Double? { total > 0 ? min(1,bytes/total) : nil }

    mutating func receive(_ line:String, now:Double) {
        let words = line.split(separator:" ")
        if words.count == 4, words[0] == "Progress", words[2] == "of",
           let n = Double(words[1]), let size = Double(words[3]),
           n.isFinite, size.isFinite, n >= 0, size >= 0 {
            if start == nil || n < bytes || size != total {
                start = now
                rate = 0
            } else if n == bytes { return }
            if let start, now-start > 0.2 { rate = n/(now-start) }
            bytes = n
            total = size
            last = now
            return
        }
        let lower = line.lowercased()
        if lower.contains("no space left") || lower.contains("disk full") {
            hint = t("Free disk space on your Mac, then retry.", "Освободи место на диске и повтори установку.")
        } else if lower.contains("permission denied") || lower.contains("not writable") {
            hint = t("Check write access to Applications and Homebrew. Retry as the Homebrew owner.", "Проверь права записи в папки Applications и Homebrew. Запусти установку из учётной записи владельца Homebrew.")
        } else if lower.contains("certificate verify failed") || lower.contains("ssl certificate") {
            hint = t("Check the Mac clock and network certificate settings.", "Проверь дату, время и сертификаты сети на Mac.")
        } else if hint.isEmpty && ["timed out","could not resolve","network is unreachable","failed to download","connection reset"].contains(where:lower.contains) {
            hint = t("Check the internet connection or try another network, then retry.", "Проверь интернет или подключись к другой сети и повтори установку.")
        }
        if !line.isEmpty { last = now }
        if let key = ["COMPONENT ","Collecting ","Downloading ","Using cached ","Building wheel for ","==> Installing ","==> Fetching ","==> Pouring ","Installing collected packages: "].first(where:line.hasPrefix) {
            let name = line.dropFirst(key.count)
            component = String(name.prefix(62))
            start = nil
            bytes = 0
            total = 0
            rate = 0
        }
    }

    func display(_ now:Double) -> String {
        let idle = max(0,Int(now-last))
        if stage == 5 || stage == 7 { return "" }
        if idle >= 90 {
            return t("No updates for \(idle) s. Check the log. Compilation may still be running.",
                     "Нет обновлений \(idle) с. Проверь журнал. Возможно, ещё идёт сборка.")
        }
        if start == nil {
            return t("Last activity \(idle) s ago", "Последняя активность \(idle) с назад")
        }
        var result = String(format:"%.1f",bytes/1e6)
        if let fraction {
            result = "\(Int(fraction*100))%   ·   " + result + String(format:" / %.1f",total/1e6)
        }
        result += t(" MB"," МБ")
        if idle >= 5 { return result + t("   ·   Waiting for data…","   ·   Ждём данные…") }
        if rate > 0 {
            result += String(format:"   ·   %.2f",rate/1e6) + t(" MB/s"," МБ/с")
            if total > bytes {
                let seconds = Int(min(86400,ceil((total-bytes)/rate)))
                result += String(format:"   ·   ≈ %02d:%02d",seconds/60,seconds%60)
            }
        }
        return result
    }
}

final class Installer: NSObject, NSApplicationDelegate, NSWindowDelegate {
    let window = NSWindow(contentRect: NSRect(x:0,y:0,width:580,height:554),
                          styleMask:[.titled,.closable,.miniaturizable],backing:.buffered,defer:false)
    let info = NSTextField(wrappingLabelWithString:"")
    let progress = NSProgressIndicator()
    let button = NSButton()
    let details = NSButton()
    var task: Process?
    var state = InstallStatus()
    var timer: Timer?
    var heading = ""

    func updateMeter() {
        let now = ProcessInfo.processInfo.systemUptime
        let text = [heading,state.component,state.display(now)].filter { !$0.isEmpty }
        info.stringValue = text.joined(separator:"\n")
        info.textColor = now-state.last >= 90 && state.stage != 5 && state.stage != 7 ? .systemOrange : .labelColor
        if let fraction = state.fraction {
            progress.isIndeterminate = false
            progress.doubleValue = fraction * 100
        } else if !progress.isIndeterminate {
            progress.isIndeterminate = true
            progress.startAnimation(nil)
        }
    }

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
            timer = Timer.scheduledTimer(withTimeInterval:1,repeats:true) { [weak self] _ in self?.updateMeter() }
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
                        } else {
                            DispatchQueue.main.async {
                                self.state.receive(line.trimmingCharacters(in:.whitespacesAndNewlines),
                                                   now:ProcessInfo.processInfo.systemUptime)
                                if line.hasPrefix("Progress ") { self.updateMeter() }
                            }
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
        state = InstallStatus(stage:n)
        if n == 6 { state.component = "Homebrew.pkg" }
        defer {
            heading = info.stringValue
            updateMeter()
        }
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
        timer?.invalidate()
        timer = nil
        info.textColor = .labelColor
        let ok = status == 0
        installed = ok
        task = nil
        progress.stopAnimation(nil)
        progress.isHidden = true
        button.isEnabled = true
        button.title = ok ? t("Open Ember","Открыть Ember") : t("Try again","Повторить")
        if !ok && !state.hint.isEmpty && status != 17 {
            info.stringValue = state.hint + "  " + String(state.component.prefix(35))
            return
        }
        if (15...18).contains(status) || status == 9 {
            let failures = [
                t("Complete Apple tool installation and retry.", "Заверши установку инструментов Apple и повтори попытку."),
                t("Could not download Homebrew. Check the network and retry.", "Не удалось скачать Homebrew. Проверь интернет и повтори попытку."),
                t("Homebrew verification failed. Retry on another network, then report the issue if it persists.", "Пакет Homebrew не прошёл проверку. Повтори загрузку через другую сеть. Если ошибка повторится, сообщи разработчику."),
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
        if ok {
            info.stringValue = t("Ready. Eject the image and open Ember from ~/Applications.",
                                 "Готово. Образ диска можно извлечь. Ember находится в папке ~/Applications.")
            return
        }
        let messages = [
            t("Check Homebrew access and the failed formula in the log, then retry.", "Проверь доступ к Homebrew и название пакета с ошибкой в журнале. Повтори установку."),
            t("Check free disk space and write access to ~/Applications.", "Проверь место на диске и права записи в ~/Applications."),
            t("Check access to PyPI and Apple Command Line Tools, then retry.", "Проверь доступ к PyPI и установку инструментов Apple. Повтори попытку."),
            t("The launch check failed. Open the log and share the last error with the developer.", "Проверка запуска не пройдена. Открой журнал и передай разработчику последнюю ошибку.")
        ]
        let reason = messages[min(state.stage,4)-1]
        info.stringValue = String(state.component.prefix(42)) + " (\(status))\n" + reason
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
