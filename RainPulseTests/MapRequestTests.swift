import XCTest
@testable import RainPulse

/// Keeps OpenWeather requests low and map pictures fresh.
final class MapRequestTests: XCTestCase {
    func testOpenWeatherImagesAreFetchedAtCoarseZoom() {
        XCTAssertEqual(RadarSource.owmCurrent.nativeMaxZoom, 6)
        XCTAssertEqual(RadarSource.owmGlobalPrecip.nativeMaxZoom, 6)
    }

    func testTileAddressChangesEveryTenMinutes() throws {
        let a = Date(timeIntervalSince1970: 1_800_000_000)          // a 10-minute boundary
        XCTAssertEqual(RadarProvider.owmBucket(a), RadarProvider.owmBucket(a.addingTimeInterval(599)))
        XCTAssertEqual(RadarProvider.owmBucket(a) + 1, RadarProvider.owmBucket(a.addingTimeInterval(600)))

        guard let url = RadarProvider.owmTileURL(layer: "precipitation_new", z: 5, x: 22, y: 14, now: a) else {
            throw XCTSkip("No OpenWeather key or map cache in this build")
        }
        let s = url.absoluteString
        XCTAssertTrue(s.contains("/precipitation_new/5/22/14.png"))
        XCTAssertTrue(s.contains("t=\(RadarProvider.owmBucket(a))"))
        if AppConfig.owmProxyHost.isEmpty {
            XCTAssertEqual(url.host, "tile.openweathermap.org")
        } else {
            XCTAssertEqual(url.host, AppConfig.owmProxyHost)
            XCTAssertFalse(s.contains("appid="), "The key must stay on the server when the map cache is used")
        }
    }

    func testEarlierCloudFrame() {
        XCTAssertEqual(NASAStyle.earlierCloudTime("2026-12-04T02:40:00Z"), "2026-12-04T02:30:00Z")
        XCTAssertEqual(NASAStyle.earlierCloudTime("2026-12-04T00:00:00Z"), "2026-12-03T23:50:00Z")
        XCTAssertNil(NASAStyle.earlierCloudTime("not a time"))
    }
}
