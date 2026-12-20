import AppKit
import Darwin

signal(SIGPIPE,SIG_IGN)
let application=NSApplication.shared
application.setActivationPolicy(.accessory)
let delegate=App()
application.delegate=delegate
application.run()
