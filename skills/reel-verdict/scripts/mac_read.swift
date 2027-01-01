// On-device reading for reels.py. Nothing leaves the Mac.
//   mac_read ocr <frame.png>...        one line per frame: name<TAB>text | text
//   mac_read stt <audio.wav> <lang>    the spoken words (macOS 26 or later)
import AVFoundation
import Foundation
import Speech
import Vision

func fail(_ message: String) -> Never {
  FileHandle.standardError.write((message + "\n").data(using: .utf8)!)
  exit(3)
}

func ocr(_ paths: [String]) {
  for path in paths {
    let request = VNRecognizeTextRequest()
    request.recognitionLevel = .accurate
    request.usesLanguageCorrection = true
    request.automaticallyDetectsLanguage = true
    let url = URL(fileURLWithPath: path)
    try? VNImageRequestHandler(url: url).perform([request])
    let lines = (request.results ?? []).compactMap { $0.topCandidates(1).first?.string }
    let text = lines.joined(separator: " | ").replacingOccurrences(of: "\n", with: " ")
    print(url.lastPathComponent + "\t" + text)
  }
}

func stt(_ path: String, _ lang: String) async throws {
  guard SpeechTranscriber.isAvailable else { fail("speech reading is not available on this Mac") }
  let want = lang.replacingOccurrences(of: "_", with: "-").lowercased()
  let base = want.split(separator: "-").first.map(String.init) ?? want
  func pick(_ all: [Locale]) -> Locale? {
    let id = { (l: Locale) in l.identifier.replacingOccurrences(of: "_", with: "-").lowercased() }
    return all.first { id($0) == want }
      ?? all.first { id($0) == base + "-us" }
      ?? all.first { id($0).hasPrefix(base + "-") }
  }
  guard pick(await SpeechTranscriber.supportedLocales) != nil else {
    fail("macOS cannot read speech in '\(lang)'")
  }
  guard let locale = pick(await SpeechTranscriber.installedLocales) else {
    fail("the macOS speech model for '\(lang)' is not installed")
  }
  let transcriber = SpeechTranscriber(locale: locale, preset: .transcription)
  let analyzer = SpeechAnalyzer(modules: [transcriber])
  let file = try AVAudioFile(forReading: URL(fileURLWithPath: path))
  let reader = Task {
    var text = ""
    for try await result in transcriber.results { text += String(result.text.characters) }
    return text
  }
  if let end = try await analyzer.analyzeSequence(from: file) {
    try await analyzer.finalizeAndFinish(through: end)
  } else {
    await analyzer.cancelAndFinishNow()
  }
  print(try await reader.value.trimmingCharacters(in: .whitespacesAndNewlines))
}

@main struct MacRead {
  static func main() async {
    let args = Array(CommandLine.arguments.dropFirst())
    switch args.first {
    case "ocr" where args.count > 1: ocr(Array(args.dropFirst()))
    case "stt" where args.count == 3:
      do { try await stt(args[1], args[2]) } catch { fail("speech reading failed: \(error)") }
    default: fail("usage: mac_read ocr <png>... | stt <wav> <lang>")
    }
  }
}
