cask "notepadcp" do
  arch arm: "arm64", intel: "x86_64"

  version "0.3.6"
  sha256 arm:   "710e6319912178f14da733c103f18a580789a30b3825103be207ded30501446b",
         intel: "19e9ccf2bd494780b14fec7b268a3635e836ed59cebe59ebb91ffc38368b4b98"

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
