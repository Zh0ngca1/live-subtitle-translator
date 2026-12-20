import AppKit
import AVFoundation
import CoreAudio
import os

enum CaptureError: Error { case unavailable, status(OSStatus), format }

func checked(_ code: OSStatus) throws {
    guard code == noErr else { throw CaptureError.status(code) }
}
private func address(_ key: AudioObjectPropertySelector) -> AudioObjectPropertyAddress {
    AudioObjectPropertyAddress(mSelector: key, mScope: kAudioObjectPropertyScopeGlobal,
                               mElement: kAudioObjectPropertyElementMain)
}
private func number(_ id: AudioObjectID, _ key: AudioObjectPropertySelector) -> UInt32 {
    var a = address(key), n: UInt32 = 4, result: UInt32 = 0
    return AudioObjectGetPropertyData(id, &a, 0, nil, &n, &result) == noErr ? result : 0
}
struct AudioSource {
    let label: String
    let ids: [AudioObjectID]
    let wholeSystem: Bool
    let bundleID: String?
    init(label:String, ids:[AudioObjectID], wholeSystem:Bool, bundleID:String?=nil) {
        self.label=label; self.ids=ids; self.wholeSystem=wholeSystem; self.bundleID=bundleID
    }
    static let all = AudioSource(label:"全部系统声音", ids:[], wholeSystem:true)

    // Chromium, Electron and media players can replace their audio helpers.
    // Resolve the parent application each time. Never cache PIDs or audio object IDs.
    static func owningBundle(_ path:String) -> URL? {
        guard let end=path.range(of:".app/Contents/")?.lowerBound else { return nil }
        return URL(fileURLWithPath:String(path[..<end])+".app",isDirectory:true)
    }
    static func playing() -> [AudioSource] {
        let system = AudioObjectID(kAudioObjectSystemObject)
        var a = address(kAudioHardwarePropertyProcessObjectList), n: UInt32 = 0
        guard AudioObjectGetPropertyDataSize(system, &a, 0, nil, &n) == noErr,
              n > 0, n < 1048576 else { return [] }
        var objects = [AudioObjectID](repeating: 0, count: Int(n)/4)
        guard objects.withUnsafeMutableBytes({ AudioObjectGetPropertyData(system, &a, 0, nil, &n, $0.baseAddress!) }) == noErr else { return [] }
        var groups: [String:AudioSource] = [:]
        for id in objects where id != 0 && number(id, kAudioProcessPropertyIsRunningOutput) == 1 {
            let pid = pid_t(bitPattern: number(id, kAudioProcessPropertyPID))
            guard pid>0, pid != getpid() else { continue }
            let app = NSRunningApplication(processIdentifier: pid)
            var bytes=[CChar](repeating:0,count:4096)
            let count=proc_pidpath(pid,&bytes,UInt32(bytes.count))
            let path=count>0 ? String(cString:bytes) : (app?.executableURL?.path ?? "")
            let parent=owningBundle(path)
            let bundle=parent.flatMap { Bundle(url:$0)?.bundleIdentifier } ?? app?.bundleIdentifier
            let key=bundle ?? "#\(pid)"
            let parentName=parent?.deletingPathExtension().lastPathComponent
            let name = parentName=="115Browser" ? "115 浏览器" :
                (parentName ?? app?.localizedName ?? bundle ?? "音频进程 \(pid)")
            let ids=(groups[key]?.ids ?? [])+[id]
            groups[key]=AudioSource(label:name,ids:ids,wholeSystem:false,bundleID:bundle)
        }
        return groups.values.sorted { $0.label.localizedStandardCompare($1.label) == .orderedAscending }
    }
}

// Bounded handoff. HAL only copies into preallocated storage, never runs a converter,
// encodes JSON or writes a pipe. A slow consumer cannot block the audio device.
final class AudioFIFO {
    private struct Storage {
        var samples: [Float]
        var count = 0
        var missed = false
    }
    private let lock: OSAllocatedUnfairLock<Storage>
    init(capacity: Int) {
        lock = OSAllocatedUnfairLock(initialState: Storage(samples: Array(repeating:0,count:capacity)))
    }
    func push(_ data: UnsafePointer<Float>, _ frames: Int) {
        _ = lock.withLockIfAvailableUnchecked { s in
            guard frames>0, frames <= s.samples.count - s.count else { s.missed=true; return }
            let offset = s.count
            s.samples.withUnsafeMutableBufferPointer {
                $0.baseAddress!.advanced(by: offset).update(from:data, count:frames)
            }
            s.count += frames
        }
    }
    func read(_ target: UnsafeMutablePointer<Float>) -> Int {
        lock.withLockUnchecked { s in
            defer { s.count=0; s.missed=false }
            if s.missed { return -1 }
            s.samples.withUnsafeBufferPointer { target.update(from:$0.baseAddress!, count:s.count) }
            return s.count
        }
    }
}

final class Resampler {
    let fifo: AudioFIFO
    private let input, output: AVAudioPCMBuffer
    private let converter: AVAudioConverter
    private var pending = Data()
    private var zeroCount = 0
    private var lastInput = 0.0
    private var tail = false
    init(rate: Double) throws {
        guard rate.isFinite, rate>=8000, rate<=384000,
              let a = AVAudioFormat(standardFormatWithSampleRate:rate,channels:1),
              let b = AVAudioFormat(commonFormat:.pcmFormatInt16,sampleRate:16000,channels:1,interleaved:false),
              let cv = AVAudioConverter(from:a,to:b),
              let src = AVAudioPCMBuffer(pcmFormat:a,frameCapacity:AVAudioFrameCount(rate/2)),
              let dst = AVAudioPCMBuffer(pcmFormat:b,frameCapacity:8704) else { throw CaptureError.format }
        fifo=AudioFIFO(capacity:Int(src.frameCapacity))
        input=src; output=dst; converter=cv
    }
    // Called only by the non-realtime consumer. Flush a missing tail briefly on pause.
    func drain(_ sink:(Data, Bool) throws -> Void) throws {
        let p=input.floatChannelData![0]
        var n=fifo.read(p)
        let now=ProcessInfo.processInfo.systemUptime
        if n<0 { throw CaptureError.unavailable }
        if n==0 {
            guard tail, now-lastInput>0.1 else { return }
            n=Int(input.format.sampleRate*0.032)
            p.update(repeating:0,count:n)
            if now-lastInput>1.4 { tail=false }
        } else { lastInput=now; tail=true }
        input.frameLength=AVAudioFrameCount(n)
        var used=false, error:NSError?
        output.frameLength=0
        let status=converter.convert(to:output,error:&error) { [self] _,state in
            if used { state.pointee = .noDataNow; return nil }
            used=true; state.pointee = .haveData; return input
        }
        guard status != .error, error==nil else { throw CaptureError.format }
        pending.append(UnsafeRawPointer(output.int16ChannelData![0]).assumingMemoryBound(to:UInt8.self),
                       count:Int(output.frameLength)*2)
        while pending.count>=2048 {
            let part=Data(pending.prefix(2048))
            pending.removeFirst(2048)
            let signal=part.contains { $0 != 0 }
            zeroCount=signal ? 0 : min(32,zeroCount+1)
            if zeroCount<=22 { try sink(part,signal) }
        }
    }
}

final class SystemTap {
    private var tap:AudioObjectID = 0, device:AudioObjectID = 0
    private var proc:AudioDeviceIOProcID?
    func start(_ source:AudioSource) throws -> Resampler {
        guard source.wholeSystem || !source.ids.isEmpty else { throw CaptureError.unavailable }
        let desc=source.wholeSystem ? CATapDescription(monoGlobalTapButExcludeProcesses:[]) :
                                       CATapDescription(monoMixdownOfProcesses:source.ids)
        desc.name="随声字幕"; desc.isPrivate=true; desc.muteBehavior = .unmuted
        do {
            try checked(AudioHardwareCreateProcessTap(desc, &tap))
            var a=address(kAudioTapPropertyFormat)
            var fmt=AudioStreamBasicDescription()
            var n=UInt32(MemoryLayout.size(ofValue:fmt))
            try checked(AudioObjectGetPropertyData(tap,&a,0,nil,&n,&fmt))
            guard fmt.mFormatID==kAudioFormatLinearPCM, fmt.mChannelsPerFrame==1,
                  fmt.mBitsPerChannel==32, fmt.mFormatFlags & kAudioFormatFlagIsFloat != 0
                else { throw CaptureError.format }
            let pipe=try Resampler(rate:fmt.mSampleRate)
            let config:[String:Any]=[
                kAudioAggregateDeviceNameKey:"随声字幕",
                kAudioAggregateDeviceUIDKey:UUID().uuidString,
                kAudioAggregateDeviceIsPrivateKey:true,
                kAudioAggregateDeviceTapAutoStartKey:true,
                kAudioAggregateDeviceTapListKey:[[kAudioSubTapUIDKey:desc.uuid.uuidString,
                                                    kAudioSubTapDriftCompensationKey:true]]
            ]
            try checked(AudioHardwareCreateAggregateDevice(config as CFDictionary,&device))
            let fifo=pipe.fifo
            try checked(AudioDeviceCreateIOProcIDWithBlock(&proc,device,nil) { _,raw,_,_,_ in
                let b=raw.pointee.mBuffers
                guard raw.pointee.mNumberBuffers==1, b.mNumberChannels==1,
                      let data=b.mData, b.mDataByteSize>0 else { return }
                fifo.push(data.assumingMemoryBound(to:Float.self),Int(b.mDataByteSize)/4)
            })
            try checked(AudioDeviceStart(device,proc))
            return pipe
        } catch { stop(); throw error }
    }
    func stop() {
        if let key=proc {
            AudioDeviceStop(device,key)
            AudioDeviceDestroyIOProcID(device,key)
            proc=nil
        }
        if device != 0 { AudioHardwareDestroyAggregateDevice(device);device=0 }
        if tap != 0 { AudioHardwareDestroyProcessTap(tap);tap=0 }
    }
    deinit { stop() }
}
