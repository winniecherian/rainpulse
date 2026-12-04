import Foundation

/// Central configuration. Values come from Info.plist, which is filled in from
/// Config/Base.xcconfig and Config/Secrets.xcconfig at build time.
enum AppConfig {
    static var appGroupID: String { info("AppGroupID") ?? "group.rainpulse" }

    /// OpenWeather key — used for radar / precipitation map tiles.
    /// Automated tests use their own OpenWeather key when one is set, so they never use up
    /// the real app's request limit.
    static var owmAPIKey: String {
        if isUITest, let test = info("OWMTestAPIKey"), !test.isEmpty { return test }
        return info("OWMAPIKey") ?? ""
    }
    /// Host of the RainPulse map cache (Cloudflare Worker), e.g. rainpulse-tiles.example.workers.dev.
    static var owmProxyHost: String { info("OWMProxyHost") ?? "" }

    /// Optional Tomorrow.io key — alternative tile source (testing only on the free plan).
    static var tomorrowAPIKey: String { info("TomorrowAPIKey") ?? "" }

    /// Optional Open-Meteo commercial key. Empty = free (non-commercial) endpoint.
    static var openMeteoAPIKey: String { info("OpenMeteoAPIKey") ?? "" }

    /// iCloud container for "Rain Truth" crowd reports.
    static var cloudContainerID: String { info("CloudContainerID") ?? "iCloud.com.neuralorbitx.rainpulse" }

    /// CloudKit needs the iCloud entitlement, which only signed builds have. Unsigned CI test
    /// builds set this to NO (Info.plist value follows CODE_SIGNING_ALLOWED), and so do tests.
    static var cloudReportsEnabled: Bool {
        guard !isUITest, ProcessInfo.processInfo.environment["XCTestConfigurationFilePath"] == nil else { return false }
        return info("CloudReportsEnabled") == "YES-YES"
    }

    /// Show the Rain Truth UI only when reports can actually be sent (or in UI tests, with samples).
    static var crowdFeaturesVisible: Bool { cloudReportsEnabled || isUITest }

    /// Apple's standard EULA. Replace with your own terms page if you write one.
    static let termsURL = URL(string: "https://www.apple.com/legal/internet-services/itunes/dev/stdeula/")!

    static var privacyURL: URL {
        if let s = info("PrivacyPolicyURL"), let url = URL(string: s) { return url }
        return URL(string: "https://rainpulse-app.web.app/privacy")!
    }

    /// True only in Debug builds launched by the UI tests.
    static var isUITest: Bool {
        #if DEBUG
        return CommandLine.arguments.contains("-UITestMode")
        #else
        return false
        #endif
    }

    /// UI tests can force a tier with "-UITestTier pro|essential|free".
    static var uiTestTier: Tier? {
        guard isUITest, let i = CommandLine.arguments.firstIndex(of: "-UITestTier"),
              i + 1 < CommandLine.arguments.count else { return nil }
        switch CommandLine.arguments[i + 1] {
        case "pro": return .pro
        case "essential": return .essential
        default: return .free
        }
    }

    static var sharedDefaults: UserDefaults {
        UserDefaults(suiteName: appGroupID) ?? .standard
    }

    private static func info(_ key: String) -> String? {
        guard let raw = Bundle.main.object(forInfoDictionaryKey: key) as? String else { return nil }
        let value = raw.trimmingCharacters(in: .whitespacesAndNewlines)
        if value.isEmpty || value.hasPrefix("$(") { return nil }
        return value
    }
}
