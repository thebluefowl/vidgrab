import Foundation
import SwiftUI

// Ported from frontend/src/format.ts.

enum Fix { case cookies, proxy, none }
struct Failure {
    var text: String, head: String, tag: String
    var fix: Fix = .none
    var retry = true
    var warn = false
}

private let explain: [(String, Failure)] = [
    ("ThrottledDownload|below throttle limit",
     Failure(text: "The site slowed this download to a crawl. Try again usually gets a faster connection.", head: "Slowed down", tag: "Slow")),
    ("DRM|drm-protected",
     Failure(text: "This video is encrypted (DRM). vidgrab does not break DRM, so it cannot be saved.", head: "Protected by DRM", tag: "DRM", retry: false)),
    ("sign in|login required|private video|members-only|account",
     Failure(text: "This needs an account. Sign in with cookies from the browser you watch it in.", head: "Needs sign-in", tag: "Sign-in", fix: .cookies)),
    ("\\[SSL\\]|SSLError|SSL_ERROR|ssl\\.c",
     Failure(text: "Could not connect to the site. Your network may be blocking it; a proxy or VPN usually gets through.", head: "Can’t reach the site", tag: "No route", fix: .proxy, warn: true)),
    ("cloudflare|anti-bot",
     Failure(text: "The site’s bot check stopped vidgrab. Open the page once in your browser, then let vidgrab use that browser’s cookies.", head: "Blocked by the site", tag: "Blocked", fix: .cookies)),
    ("403|forbidden",
     Failure(text: "The site refused the download. Signing in with your browser’s cookies usually fixes it.", head: "Blocked by the site", tag: "Blocked", fix: .cookies)),
    ("404|not found|no longer available|removed",
     Failure(text: "The video was removed, or the link is wrong.", head: "Link is dead", tag: "Dead link", retry: false)),
    ("not available in your country|geo.?restrict|geo.?block",
     Failure(text: "Blocked in your region. A proxy may get around it.", head: "Blocked in your region", tag: "Region", fix: .proxy)),
    ("unsupported url|no video|unable to extract",
     Failure(text: "vidgrab could not find a video on that page. Try the link to the video itself rather than the page around it.", head: "No video found", tag: "No video", retry: false)),
    ("no space left|disk full",
     Failure(text: "The disk is full. Free some space, then press Try again.", head: "Disk is full", tag: "Disk full")),
    ("timed out|timeout|connection reset|network is unreachable|temporary failure",
     Failure(text: "The connection dropped. Try again picks up where it stopped.", head: "Connection dropped", tag: "No route", fix: .proxy, warn: true)),
    ("ffmpeg",
     Failure(text: "This step needs ffmpeg, which is not installed. Press Download in the banner at the top, then Try again.", head: "ffmpeg is missing", tag: "ffmpeg")),
]

func failure(_ msg: String) -> Failure {
    for (re, f) in explain where msg.range(of: re, options: [.regularExpression, .caseInsensitive]) != nil { return f }
    return Failure(text: msg.isEmpty ? "Something went wrong." : msg, head: "Couldn’t save", tag: "Failed")
}

func sizeText(_ n: Double) -> String {
    if n <= 0 { return "—" }
    let units = ["B", "KB", "MB", "GB", "TB"]
    var v = n, i = 0
    while v >= 1024 && i < units.count - 1 { v /= 1024; i += 1 }
    return String(format: i > 1 ? "%.1f %@" : "%.0f %@", v, units[i])
}

func clockText(_ seconds: Double) -> String {
    if seconds <= 0 { return "" }
    let s = Int(seconds.rounded()), h = s / 3600, m = (s % 3600) / 60
    return (h > 0 ? "\(h)h " : "") + (h > 0 || m > 0 ? "\(m)m " : "") + "\(s % 60)s"
}

func shortenHome(_ p: String) -> String {
    p.replacingOccurrences(of: "^/Users/[^/]+", with: "~", options: .regularExpression)
}

func cleanTitle(_ t: String) -> String {
    var s = t.replacingOccurrences(of: "^\\[[^\\]]+\\]\\s*", with: "", options: .regularExpression)
    if s.hasPrefix("http://") || s.hasPrefix("https://"), let u = URL(string: s) {
        let leaf = u.pathComponents.filter { $0 != "/" }.last ?? ""
        let words = (leaf as NSString).deletingPathExtension
            .replacingOccurrences(of: "[-_+]+", with: " ", options: .regularExpression)
            .trimmingCharacters(in: .whitespaces)
        return [site(s), words].filter { !$0.isEmpty }.joined(separator: " · ")
    }
    if !s.contains(where: \.isWhitespace), s.contains(where: { $0 == "-" || $0 == "_" }) {
        s = s.replacingOccurrences(of: "[-_]+", with: " ", options: .regularExpression)
    }
    return s
}

func site(_ url: String) -> String {
    (URL(string: url)?.host ?? "").replacingOccurrences(of: "^www\\.", with: "", options: .regularExpression)
}

func qualityLabel(_ fmt: String) -> String {
    ["best": "Best", "1080p": "1080p", "720p": "720p", "480p": "480p", "smallest": "Smallest", "audio": "Audio"][fmt] ?? "—"
}

/// Self-describing label for the bar's quality menu.
func qualityMenuLabel(_ fmt: String) -> String {
    ["best": "Best quality", "1080p": "1080p", "720p": "720p", "480p": "480p", "smallest": "Smallest file", "audio": "Audio only"][fmt] ?? "Quality"
}

func whenText(_ ts: Double, time: Bool = false) -> String {
    if ts <= 0 { return "—" }
    let d = Date(timeIntervalSince1970: ts), cal = Calendar.current
    let days = cal.dateComponents([.day], from: cal.startOfDay(for: d), to: cal.startOfDay(for: Date())).day ?? 0
    let f = DateFormatter()
    let day: String
    if days <= 0 { day = "Today" } else if days == 1 { day = "Yesterday" }
    else if days < 7 { f.dateFormat = "EEEE"; day = f.string(from: d) }
    else { f.dateFormat = "MMM d"; day = f.string(from: d) }
    guard time else { return day }
    f.dateFormat = nil; f.dateStyle = .none; f.timeStyle = .short
    return "\(day), \(f.string(from: d))"
}

func swatch(_ url: String) -> LinearGradient {
    var h: UInt32 = 0
    for c in url.unicodeScalars { h = h &* 31 &+ c.value }
    let hue = Double(h % 360) / 360
    return LinearGradient(colors: [Color(hue: hue, saturation: 0.3, brightness: 0.45), Color(hue: hue, saturation: 0.3, brightness: 0.2)],
                          startPoint: .top, endPoint: .bottom)
}
