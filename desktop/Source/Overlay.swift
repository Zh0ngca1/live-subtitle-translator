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

    init() {
        window.isOpaque=false;window.backgroundColor = .clear;window.hasShadow=false
        window.level = .floating
        window.collectionBehavior=[.canJoinAllSpaces,.fullScreenAuxiliary,.ignoresCycle,.stationary]
        window.hidesOnDeactivate=false;window.ignoresMouseEvents=true;window.isReleasedWhenClosed=false
        window.isExcludedFromWindowsMenu=true
        let view=NSView()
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
        reader.show(s,now:now)
        refresh()
    }
    func hide() {
        reader=Reader();toast=""
        refresh()
    }
    func refresh() {
        expiry?.invalidate();expiry=nil
        let t=now
        reader.advance(t)
        let cue=reader.rows.map(\.title).joined(separator:"\n")
        let notice=toastUntil>t && (cue.isEmpty || important) ? toast : ""
        let title=[notice,cue].filter{!$0.isEmpty}.joined(separator:"\n")
        guard !title.isEmpty else {window.orderOut(nil);label.stringValue="";return}
        let available=NSScreen.screens.first(where:{$0==screen}) ?? NSScreen.main
        guard let f=available?.visibleFrame else {return}
        let font=NSFont.systemFont(ofSize:cue.isEmpty ? 16 : fontSize,weight:.semibold)
        label.font=font;label.stringValue=title
        let pad:CGFloat = cue.isEmpty ? 9 : 12
        let limit=min(f.width*0.84, font.pointSize*34)
        let width=min(limit,ceil((title as NSString).size(withAttributes:[.font:font]).width)+12)
        let height=ceil(label.cell!.cellSize(forBounds:NSRect(x:0,y:0,width:width,height:2000)).height)+3
        let w=width+32,h=height+2*pad
        let inset=max(22,f.height*0.07)
        let origin=NSPoint(x:f.midX-w/2,y:top ? f.maxY-inset-h : f.minY+inset)
        window.setFrame(NSRect(origin:origin,size:NSSize(width:w,height:h)).integral,display:false)
        label.frame=NSRect(x:16,y:pad,width:width,height:height)
        window.orderFrontRegardless()
        let at=min(reader.rows.map(\.until).min() ?? toastUntil,notice.isEmpty ? .infinity : toastUntil)
        let timer=Timer(timeInterval:max(0.02,at-t),repeats:false) { [weak self] _ in self?.refresh() }
        expiry=timer;RunLoop.main.add(timer,forMode:.common)
    }
}
