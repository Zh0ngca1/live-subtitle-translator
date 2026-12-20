import AppKit
import ServiceManagement

final class App: NSObject, NSApplicationDelegate, NSMenuDelegate {
    // A fixed width keeps the same click target through starting, active and idle.
    let bar = NSStatusBar.system.statusItem(withLength:44)
    let menu = NSMenu()
    let sources = NSMenu()
    let overlay = Overlay()
    private(set) var current: Listening?
    var newSession: (AudioSource)->Listening = { Session(source:$0) }
    var preferences=UserDefaults.standard
    var audioSources: ()->[AudioSource] = { AudioSource.playing() }
    var appIsOpen: (String)->Bool = { !NSRunningApplication.runningApplications(withBundleIdentifier:$0).isEmpty }
    private var remember:Bool { preferences.object(forKey:"RememberSelection") as? Bool ?? true }
    private var savedID:String? {
        get { remember ? preferences.string(forKey:"PreferredAudioBundle") : nil }
        set {
            if remember, let id=newValue {preferences.set(id,forKey:"PreferredAudioBundle")}
            else {
                preferences.removeObject(forKey:"PreferredAudioBundle")
                preferences.removeObject(forKey:"PreferredAudioName")
            }
        }
    }
    private func save(_ source:AudioSource?) {
        savedID=source?.bundleID
        if savedID != nil { preferences.set(source?.label,forKey:"PreferredAudioName") }
    }
    private var watcher:DispatchSourceFileSystemObject?
    private var lastRequest=""
    private var folder:URL {Bundle.main.bundleURL.deletingLastPathComponent()}
    private var launcher:URL {folder.deletingLastPathComponent().appendingPathComponent("Mac.command")}
    private var managed:Bool {FileManager.default.fileExists(atPath:launcher.path)}
    private func watchMaintenance(){
        guard managed else{return}
        let fd=Darwin.open(folder.path,O_EVTONLY)
        guard fd>=0 else{return}
        let source=DispatchSource.makeFileSystemObjectSource(fileDescriptor:fd,eventMask:.write,queue:.main)
        source.setEventHandler{[weak self] in
            guard let self,
                  let code=try? String(contentsOf:self.folder.appendingPathComponent(".maintenance"),encoding:.ascii),
                  code.count==20,code.allSatisfy({$0.isHexDigit}),code != self.lastRequest else{return}
            self.lastRequest=code
            do{
                try (code+(self.active ? " busy":"")).write(to:self.folder.appendingPathComponent(".ack"),atomically:true,encoding:.ascii)
                if !self.active {self.quit()}
            }catch{}
        }
        source.setCancelHandler{Darwin.close(fd)}
        watcher=source;source.resume()
    }
    @objc func maintain(_ sender:NSMenuItem){
        if active {overlay.notify("请先停止听译再维护");return}
        let process=Process()
        process.executableURL=URL(fileURLWithPath:"/bin/sh")
        process.arguments=[launcher.path,sender.tag==1 ? "update":"repair"]
        process.standardInput=FileHandle.nullDevice
        process.standardOutput=FileHandle.nullDevice;process.standardError=FileHandle.nullDevice
        do{try process.run()}catch{overlay.notify("请从安装目录打开 Mac.command")}
    }
    private var waiting:Timer?
    private var waitingSince=0.0
    private var active:Bool {current != nil || waiting != nil}
    private var nextTitle:String {
        guard let id=savedID else {return "全部系统声音"}
        if let name=preferences.string(forKey:"PreferredAudioName"), !name.isEmpty {return name}
        if id=="org.115browser.115Browser" {return "115 浏览器"}
        return NSWorkspace.shared.urlForApplication(withBundleIdentifier:id)?.deletingPathExtension().lastPathComponent ?? "上次应用"
    }
    private var idle:String {"点击听译 · "+nextTitle+" · 右键设置"}
    private var state=""
    private func status(_ icon:String, _ text:String) {
        state=text
        bar.button?.title=icon
        bar.button?.toolTip="随声字幕 · "+text
        bar.button?.setAccessibilityLabel(active ? "停止听译" : "开始听译 · "+nextTitle)
    }

    func applicationDidFinishLaunching(_ notification:Notification) {
        overlay.prefs=preferences
        watchMaintenance()
        menu.delegate=self
        sources.delegate=self
        if let button=bar.button {
            button.target=self
            button.action=#selector(clicked(_:))
            button.sendAction(on:[.leftMouseUp,.rightMouseUp])
        }
        status("译",idle)
        NSWorkspace.shared.notificationCenter.addObserver(self,selector:#selector(sleep),name:NSWorkspace.willSleepNotification,object:nil)
        if CommandLine.arguments.contains("--enable-login") {
            setLaunchAtLogin(true)
            if Self.loginState=="requiresApproval" {
                overlay.notify("请在系统设置中允许登录时启动，右键「译」可前往设置")
            }
        }
        if CommandLine.arguments.contains("--status") || CommandLine.arguments.contains("--enable-login") {
            print("login=\(Self.loginState) idle=\(current == nil) button=\(bar.button?.title ?? "-") remember=\(remember)")
            fflush(stdout)
        }
    }
    func applicationShouldHandleReopen(_ sender:NSApplication,hasVisibleWindows flag:Bool)->Bool {
        // Relaunching from Finder should never turn on audio capture.
        overlay.chooseScreen()
        overlay.notify(!active ? "菜单栏「译」· 左键听译，右键设置" : "正在听译 · 点菜单栏「译」停止")
        return true
    }

    static func wantsMenu(_ event:NSEvent?)->Bool {
        event?.type == .rightMouseUp || event?.modifierFlags.contains(.control)==true
    }
    @objc func clicked(_ button:NSStatusBarButton) {
        if Self.wantsMenu(NSApp.currentEvent) {
            button.highlight(true)
            defer {button.highlight(false)}
            menu.popUp(positioning:nil, at:NSPoint(x:0,y:button.isFlipped ? button.bounds.maxY+4 : -4), in:button)
        } else { toggle() }
    }
    @objc func toggle() {
        if active {stop();return}
        guard let id=savedID else {begin(.all);return}
        resumeSelection(id)
    }
    private func resumeSelection(_ id:String) {
        if let match=audioSources().first(where:{$0.bundleID==id}) {
            begin(match)
        } else if !appIsOpen(id) {
            // Only widen the source after a user-initiated start, never mid-capture.
            let missing=nextTitle
            savedID=nil
            begin(.all,missing:missing)
        } else if waiting==nil {
            overlay.chooseScreen()
            waitingSince=ProcessInfo.processInfo.systemUptime
            let timer=Timer(timeInterval:1,repeats:true) { [weak self] t in
                guard let self, self.waiting===t else {t.invalidate();return}
                if ProcessInfo.processInfo.systemUptime-self.waitingSince>=45 {
                    self.stop();self.overlay.notify("没有声音，已停止")
                } else {self.resumeSelection(id)}
            }
            waiting=timer
            RunLoop.main.add(timer,forMode:.common)
            status("译…","等待 "+nextTitle+" 播放 · 点一下取消")
            overlay.notify("等待 "+nextTitle+" 播放")
        }
    }
    @discardableResult private func item(_ title:String,_ action:Selector?=nil, in parent:NSMenu?=nil)->NSMenuItem {
        let row=NSMenuItem(title:title,action:action,keyEquivalent:"")
        row.target=self; (parent ?? menu).addItem(row)
        return row
    }
    func menuNeedsUpdate(_ updating:NSMenu) {
        if updating===sources {
            sources.removeAllItems()
            let playing=audioSources()
            if playing.isEmpty {item("请先播放音频，再打开此列表",in:sources)}
            for source in playing {
                let row=item(source.label,#selector(selectSource(_:)),in:sources)
                row.representedObject=source
                let selected=current.map { $0.source.ids==source.ids } ?? (savedID != nil && savedID==source.bundleID)
                row.state=selected ? .on : .off
            }
            return
        }
        menu.removeAllItems()
        item(state)
        item(active ? "停止听译" : "开始听译 · "+nextTitle,#selector(toggle))
        if current?.source.wholeSystem==false || waiting != nil || (!active && savedID != nil) {
            item("切回全部系统声音",#selector(listenAll))
        }
        if !overlay.history.isEmpty {item(overlay.reviewing ? "返回实时字幕" : "回看最近字幕",#selector(review))}
        item("只听某个应用").submenu=sources
        let rememberOption=item("记住这次选择",#selector(changeRemember))
        rememberOption.state=remember ? .on : .off
        rememberOption.toolTip="关闭后，下次点「译」听全部系统声音"
        menu.addItem(.separator())
        let settings=NSMenu()
        item("字幕外观").submenu=settings
        for (name,size) in [("小",20),("标准",25),("大",32),("特大",40)] {
            let row=item(name,#selector(resize(_:)),in:settings)
            row.tag=size;row.state=Int(overlay.fontSize)==size ? .on : .off
        }
        settings.addItem(.separator())
        item(overlay.top ? "移到屏幕下方" : "移到屏幕上方",#selector(flip),in:settings)
        item("移到当前屏幕",#selector(move),in:settings)
        item("恢复默认位置",#selector(resetPos),in:settings)
        item("鼠标穿透",#selector(pass),in:settings).state=preferences.bool(forKey:"ClickThrough") ? .on : .off
        let login=SMAppService.mainApp.status
        let setting=item(login == .requiresApproval ? "登录时启动 · 前往系统设置允许" : "登录时启动",#selector(changeLogin))
        setting.state=login == .enabled ? .on : .off
        if managed {
            item("一键更新",#selector(maintain(_:))).tag=1
            item("检查并修复",#selector(maintain(_:))).tag=2
        }
        item("使用说明",#selector(help))
        menu.addItem(.separator())
        item("退出随声字幕",#selector(quit)).keyEquivalent="q"
    }

    static var loginState:String {
        switch SMAppService.mainApp.status {
        case .enabled: return "enabled"
        case .requiresApproval: return "requiresApproval"
        case .notRegistered: return "notRegistered"
        default: return "unavailable"
        }
    }
    private func setLaunchAtLogin(_ enabled:Bool) {
        let service=SMAppService.mainApp
        do {
            if enabled {
                if service.status != .enabled && service.status != .requiresApproval { try service.register() }
            } else {try service.unregister()}
        } catch {
            if service.status != .requiresApproval {
                overlay.notify("登录项设置未生效，请在系统设置中检查")
            }
        }
    }
    @objc func changeLogin() {
        let old=SMAppService.mainApp.status
        if old != .requiresApproval {setLaunchAtLogin(old != .enabled)}
        if SMAppService.mainApp.status == .requiresApproval {SMAppService.openSystemSettingsLoginItems()}
    }
    @objc func changeRemember() {
        let enabled = !remember
        preferences.set(enabled,forKey:"RememberSelection")
        save(enabled ? current?.source : nil)
        if !active {status("译",idle)}
    }
    @objc func listenAll() {
        savedID=nil
        begin(.all)
    }
    @objc func selectSource(_ sender:NSMenuItem) {
        guard let source=sender.representedObject as? AudioSource else {return}
        save(source)
        if current?.source.ids != source.ids {begin(source)}
    }
    private func begin(_ source:AudioSource,missing:String?=nil) {
        stop()
        overlay.chooseScreen()
        let session=newSession(source)
        current=session
        status("译…","正在启动 · 点一下取消")
        session.onEvent={ [weak self,weak session] kind,text in
            guard let self, let session, self.current===session else {return}
            switch kind {
            case "ready":
                self.status("译 ●","正在听译 · "+source.label+" · 点一下停止")
                if let name=missing {
                    self.overlay.notify("未找到「"+name+"」，已切换为默认的全部系统声音",important:true)
                } else {self.overlay.notify("已开启 · "+source.label)}
            case "cue": self.overlay.show(text)
            case "warning": self.overlay.notify(text)
            case "handoff": self.stop();self.overlay.notify("已切换到网页字幕")
            case "error": self.stop();self.status("译 !",text);self.overlay.notify(text)
            default:break
            }
        }
        do {try session.start()} catch {
            stop();status("译 !","无法启动，请检查随声字幕安装位置")
            overlay.notify(state)
        }
    }
    @objc func stop() {
        waiting?.invalidate();waiting=nil
        let old=current
        current=nil
        old?.stop()
        overlay.hide()
        status("译",idle)
    }
    @objc func sleep(_ note:Notification) {stop()}
    @objc func resize(_ sender:NSMenuItem) {overlay.fontSize=CGFloat(sender.tag);overlay.notify("字号已调整")}
    @objc func review(){overlay.toggleReview()}
    @objc func resetPos(){overlay.top=false;overlay.resetPosition();overlay.notify("已恢复字幕位置")}
    @objc func pass(){preferences.set(!preferences.bool(forKey:"ClickThrough"),forKey:"ClickThrough");overlay.refresh()}
    @objc func flip() {overlay.resetPosition();overlay.top.toggle();overlay.notify("字幕位置已调整")}
    @objc func move() {overlay.chooseScreen();overlay.notify("字幕已移到这里")}
    @objc func help() {
        NSWorkspace.shared.open(Bundle.main.bundleURL.deletingLastPathComponent().appendingPathComponent("Guide.txt"))
    }
    @objc func quit() {NSApp.terminate(nil)}
    func applicationWillTerminate(_ notification:Notification) {stop()}
}
