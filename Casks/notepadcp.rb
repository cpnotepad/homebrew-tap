cask "notepadcp" do
  arch arm: "arm64", intel: "x86_64"

  version "0.3.5"
  sha256 arm:   "2a17c65538e1a0dc572fc33ec7885cfe29d7bb34450c63f73e9a2a8d3942cbc9",
         intel: "8694bb507baa88639ba0eca18153d34b67f9a420d539e83546fbda71e0c2cf7d"

  url "https://github.com/cpnotepad/notepadcp/releases/download/v#{version}/NotepadCP-#{version}-macos-#{arch}.zip"
  name "NotepadCP"
  desc "Native text and code editor"
  homepage "https://cpnotepad.github.io/"

  livecheck do
    url :url
    strategy :github_latest
  end

  depends_on :macos

  app "NotepadCP.app"

  uninstall quit: "app.notepadcp.editor"
end
