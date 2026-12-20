import AppKit

struct Reader {
    struct Line {
        let title:String
        var until:Double
    }
    var rows:[Line]=[], pending:[String]=[]
    mutating func show(_ title:String, now:Double) {
        if pending.count>=4 { pending.removeFirst() }
        pending.append(title)
        advance(now)
    }
    mutating func advance(_ now:Double) {
        rows.removeAll { $0.until<=now }
        while rows.count<2 && !pending.isEmpty {
            let s=pending.removeFirst()
            let duration=min(9.0,max(2.3,1.55+Double(s.count)*0.185))
            rows.append(Line(title:s,until:now+duration))
        }
    }
}

final class SubtitleSurface:NSView {
    weak var owner:Overlay?
    var press:NSPoint?, initial:NSPoint?
    var moved=false
    override func acceptsFirstMouse(for event:NSEvent?)->Bool { true }
    override func hitTest(_ p:NSPoint)->NSView? { self }
    override func resetCursorRects(){addCursorRect(bounds,cursor:.openHand)}
    override func mouseDown(with e:NSEvent){
        press=NSEvent.mouseLocation;initial=window?.frame.origin;moved=false
        owner?.pin(true)
    }
    override func mouseDragged(with e:NSEvent){
        guard let p=press,let origin=initial else{return}
        let point=NSEvent.mouseLocation,dx=point.x-p.x,dy=point.y-p.y
        guard moved || hypot(dx,dy)>4 else{return}
        moved=true
        owner?.move(to:NSPoint(x:origin.x+dx,y:origin.y+dy))
    }
    override func mouseUp(with e:NSEvent){
        guard press != nil else{return}
        press=nil
        if moved {owner?.savePosition()} else {owner?.toggleReview()}
        owner?.pin(false)
    }
    override func scrollWheel(with e:NSEvent){
        guard abs(e.scrollingDeltaY)>0.1 else{return}
        if e.momentumPhase.isEmpty {owner?.scroll(e.scrollingDeltaY>0 ? 1 : -1)}
    }
    override func mouseEntered(with event:NSEvent){owner?.cancelReturn()}
    override func mouseExited(with event:NSEvent){owner?.returnLater()}
    override func updateTrackingAreas(){
        super.updateTrackingAreas()
        trackingAreas.forEach(removeTrackingArea)
        addTrackingArea(NSTrackingArea(rect:.zero,options:[.activeAlways,.mouseEnteredAndExited,.inVisibleRect],owner:self,userInfo:nil))
    }
}

final class Overlay {
    let window=NSPanel(contentRect:NSRect(x:0,y:0,width:420,height:72),
                       styleMask:[.nonactivatingPanel,.borderless],backing:.buffered,defer:false)
    private let label=NSTextField(wrappingLabelWithString:"")
    private var screen:NSScreen?
    private var reader=Reader()
    private(set) var toast=""
    private var important=false
    private var toastUntil=0.0
    private var expiry:Timer?
    private var now:Double { ProcessInfo.processInfo.systemUptime }
    var fontSize:CGFloat = 25 { didSet { refresh() } }
    var top=false { didSet { refresh() } }

    var prefs=UserDefaults.standard
    private var pinned=false
    private(set) var history=[String]()
    private(set) var snapshot=[String]()
    private(set) var pageEnd=0
    private var unread=0, lastWheel=0.0
    private var returnTimer:Timer?
    var reviewing:Bool { !snapshot.isEmpty }
    func pin(_ value:Bool){pinned=value;if value{cancelReturn()}else{refresh()}}
    func cancelReturn(){returnTimer?.invalidate();returnTimer=nil}
    func returnLater(){
        cancelReturn()
        guard reviewing && !pinned else{return}
        returnTimer=Timer.scheduledTimer(withTimeInterval:4,repeats:false){[weak self] _ in
            guard let self,self.reviewing,!self.window.frame.contains(NSEvent.mouseLocation) else{return}
            self.toggleReview()
        }
    }
    func toggleReview(){
        cancelReturn()
        if reviewing {
            snapshot.removeAll();pageEnd=0
            if reader.rows.isEmpty,let last=history.last {reader.show(last,now:now)}
        } else {
            guard !history.isEmpty else{notify("还没有字幕");return}
            snapshot=history;pageEnd=snapshot.count;unread=0
        }
        refresh()
    }
    func scroll(_ direction:Int) {
        guard now-lastWheel>0.105 else{return}
        lastWheel=now;cancelReturn()
        if !reviewing {if direction>0{toggleReview()};return}
        if direction<0 && pageEnd==snapshot.count {toggleReview();return}
        pageEnd=max(min(5,snapshot.count),min(snapshot.count,pageEnd-direction))
        refresh()
    }
    private func clamp(_ p:NSPoint,_ f:NSRect,_ size:NSSize)->NSPoint {
        NSPoint(x:max(f.minX,min(f.maxX-size.width,p.x)),y:max(f.minY,min(f.maxY-size.height,p.y)))
    }
    func move(to p:NSPoint){
        guard let s=NSScreen.screens.first(where:{$0.frame.contains(NSEvent.mouseLocation)}) ?? screen ?? NSScreen.main else{return}
        screen=s
        window.setFrameOrigin(clamp(p,s.visibleFrame,window.frame.size))
    }
    func savePosition(){
        guard let f=(screen ?? NSScreen.main)?.visibleFrame else{return}
        let r=window.frame
        prefs.set([Double((r.midX-f.minX)/f.width),Double((r.midY-f.minY)/f.height)],forKey:"CaptionAnchor")
    }
    func resetPosition(){prefs.removeObject(forKey:"CaptionAnchor");refresh()}
    init() {
        window.isOpaque=false;window.backgroundColor = .clear;window.hasShadow=false
        window.level = .floating
        window.collectionBehavior=[.canJoinAllSpaces,.fullScreenAuxiliary,.ignoresCycle,.stationary]
        window.hidesOnDeactivate=false;window.ignoresMouseEvents=true;window.isReleasedWhenClosed=false
        window.isExcludedFromWindowsMenu=true
        let view=SubtitleSurface();view.owner=self;view.toolTip="拖动移动 · 点一下或上滚回看 · 再点返回"
        view.wantsLayer=true
        view.layer?.backgroundColor=NSColor.black.withAlphaComponent(0.79).cgColor
        view.layer?.cornerRadius=12
        window.contentView=view
        label.isSelectable=false; label.alignment = .center; label.textColor = .white
        label.maximumNumberOfLines=0; label.lineBreakMode = .byWordWrapping
        view.addSubview(label)
    }
    func chooseScreen() {
        screen=NSScreen.screens.first(where:{$0.frame.contains(NSEvent.mouseLocation)}) ?? NSScreen.main
        refresh()
    }
    func notify(_ s:String,important:Bool=false) {
        self.important=important;toast=s; toastUntil=now+(important ? 3 : 2);refresh()
    }
    func show(_ s:String) {
        guard !s.isEmpty else {return}
        if !important {toast=""}
        if history.count>=80 {history.removeFirst()}
        history.append(s)
        if reviewing {unread+=1}
        reader.show(s,now:now)
        refresh()
    }
    func hide() {
        cancelReturn();pinned=false;history=[];snapshot=[];pageEnd=0;unread=0
        (window.contentView as? SubtitleSurface)?.press=nil
        reader=Reader();toast=""
        refresh()
    }
    func refresh() {
        guard !pinned else{return}
        expiry?.invalidate();expiry=nil
        let t=now
        reader.advance(t)
        let cue=reviewing ? snapshot[max(0,pageEnd-5)..<pageEnd].joined(separator:"\n") : reader.rows.map(\.title).joined(separator:"\n")
        let count=unread>0 ? " · 新增 \(unread) 句" : ""
        let notice=reviewing ? "回看  \(pageEnd)/\(snapshot.count) · 滚动翻阅 · 点击返回"+count : toastUntil>t && (cue.isEmpty || important) ? toast : ""
        let title=[notice,cue].filter{!$0.isEmpty}.joined(separator:"\n")
        window.ignoresMouseEvents=cue.isEmpty || (prefs.bool(forKey:"ClickThrough") && !reviewing)
        guard !title.isEmpty else {window.orderOut(nil);label.stringValue="";return}
        let available=NSScreen.screens.first(where:{$0==screen}) ?? NSScreen.main
        guard let f=available?.visibleFrame else {return}
        let font=NSFont.systemFont(ofSize:reviewing ? min(19,fontSize) : cue.isEmpty ? 16 : fontSize,weight:.semibold)
        label.font=font;label.stringValue=title
        let pad:CGFloat = cue.isEmpty ? 9 : 12
        let limit=min(f.width*0.84, font.pointSize*34)
        let width=reviewing ? min(f.width*0.84,680) : min(limit,ceil((title as NSString).size(withAttributes:[.font:font]).width)+12)
        let height=ceil(label.cell!.cellSize(forBounds:NSRect(x:0,y:0,width:width,height:2000)).height)+3
        let w=width+32,h=min(f.height*0.84,height+2*pad)
        let inset=max(22,f.height*0.07)
        var origin=NSPoint(x:f.midX-w/2,y:top ? f.maxY-inset-h : f.minY+inset)
        if let xy=prefs.array(forKey:"CaptionAnchor") as? [Double],xy.count==2 {
            origin=clamp(NSPoint(x:f.minX+xy[0]*f.width-w/2,y:f.minY+xy[1]*f.height-h/2),f,NSSize(width:w,height:h))
        }
        window.setFrame(NSRect(origin:origin,size:NSSize(width:w,height:h)).integral,display:false)
        label.frame=NSRect(x:16,y:pad,width:width,height:h-2*pad)
        window.orderFrontRegardless()
        guard !reviewing else{return}
        let at=min(reader.rows.map(\.until).min() ?? toastUntil,notice.isEmpty ? .infinity : toastUntil)
        let timer=Timer(timeInterval:max(0.02,at-t),repeats:false) { [weak self] _ in self?.refresh() }
        expiry=timer;RunLoop.main.add(timer,forMode:.common)
    }
}
