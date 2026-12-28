cask "notepadcp" do
  arch arm: "arm64", intel: "x86_64"

  version "0.3.7"
  sha256 arm:   "7b017cd8d3fb187a560d53c77f4b04d802b11807cab461955118e286c9efb799",
         intel: "f943c93e0e3618028a0479cd4df05d55724a94cc617c0f7c1fc13b26198a4057"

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
