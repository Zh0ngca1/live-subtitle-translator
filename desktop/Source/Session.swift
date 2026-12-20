import Foundation

/// One worker and one source per run. No listener socket, capture logs or audio files.
protocol Listening: AnyObject {
    var source: AudioSource { get }
    var onEvent: ((String,String)->Void)? { get set }
    func start() throws
    func stop()
}

final class Session: Listening {
    let source:AudioSource
    private let tap=SystemTap()
    private let worker=Process(), input=Pipe(), output=Pipe()
    private let sender=DispatchQueue(label:"local.captions.feed",qos:.userInitiated)
    private var timer:DispatchSourceTimer?
    private var stopped=false, running=false, heard=false
    private var activity=0.0
    private var displayedSilence=false
    var onEvent:((String,String)->Void)?

    init(source: AudioSource) {
        self.source=source
    }

    func start() throws {
        let home=Bundle.main.bundleURL.deletingLastPathComponent()
        guard let python=Bundle.main.object(forInfoDictionaryKey:"CaptionPython") as? String,
              let script=Bundle.main.url(forResource:"bridge",withExtension:"py"),
              FileManager.default.fileExists(atPath:home.appendingPathComponent("../host/engine.py").standardized.path)
        else {throw CaptureError.unavailable}
        worker.executableURL=URL(fileURLWithPath:python)
        worker.arguments=["-IBu",script.path]
        worker.standardInput=input; worker.standardOutput=output; worker.standardError=FileHandle.nullDevice
        worker.terminationHandler={ [weak self] _ in
            DispatchQueue.main.asyncAfter(deadline:.now()+0.2) {
                self?.notify("error","听译服务已退出，请检查本机安装")
            }
        }
        try worker.run()
        let read=output.fileHandleForReading
        DispatchQueue.global(qos:.userInitiated).async { [weak self] in
            var buffer=Data()
            while true {
                let chunk=read.availableData
                if chunk.isEmpty { break }
                buffer.append(chunk)
                if buffer.count>65536 { break }
                while let end=buffer.firstIndex(of:10) {
                    let row=buffer[..<end]
                    defer { buffer.removeSubrange(...end) }
                    guard let obj=try? JSONSerialization.jsonObject(with:Data(row)) as? [String:Any],
                          let kind=obj["type"] as? String else { continue }
                    let text=obj["text"] as? String ?? ""
                    DispatchQueue.main.async { [weak self] in self?.notify(kind,text) }
                }
            }
        }
        DispatchQueue.main.asyncAfter(deadline:.now()+30) { [weak self] in
            guard let self, !self.running else {return}
            self.notify("error","启动超时，请检查本机模型")
        }
    }
    private func notify(_ kind:String,_ text:String) {
        guard !stopped else { return }
        if kind=="ready" && !running {
            running=true
            do {
                let pipe=try tap.start(source)
                startFeed(pipe)
            } catch {
                onEvent?("error","无法取音，请检查系统音频录制权限")
                return
            }
        }
        onEvent?(kind,text)
    }
    private func startFeed(_ pipe:Resampler) {
        let clock=DispatchSource.makeTimerSource(queue:sender)
        let write=input.fileHandleForWriting
        activity=ProcessInfo.processInfo.systemUptime
        clock.schedule(deadline:.now()+0.032,repeating:.milliseconds(32),leeway:.milliseconds(4))
        clock.setEventHandler { [weak self] in
            guard let self else { return }
            let now=ProcessInfo.processInfo.systemUptime
            do {
                try pipe.drain { frame,signal in
                    if signal { self.activity=now; self.heard=true; self.displayedSilence=false }
                    try write.write(contentsOf:frame)
                }
            } catch {
                DispatchQueue.main.async { [weak self] in self?.notify("error","听译中断，点「译」重试") }
                return
            }
            if !self.heard && now-self.activity>9 && !self.displayedSilence {
                self.displayedSilence=true
                DispatchQueue.main.async { [weak self] in self?.notify("warning","没收到声音，请检查音源或系统音频录制权限") }
            }
            if now-self.activity>(self.heard ? 300 : 45) {
                DispatchQueue.main.async { [weak self] in self?.notify("error","长时间没有声音，已停止") }
            }
        }
        timer=clock;clock.resume()
    }
    func stop() {
        if stopped {return}
        stopped=true
        timer?.cancel(); timer=nil
        tap.stop()
        let write=input.fileHandleForWriting
        sender.async { try? write.close() }
        // Closing stdin lets the engine clean up the Ollama instance it owns.
        let child=worker
        DispatchQueue.global().asyncAfter(deadline:.now()+7) {
            if child.isRunning {child.terminate()}
        }
    }
}
