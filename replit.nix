{ pkgs }: {
  deps = [
    pkgs.python310Full
    pkgs.ffmpeg
    pkgs.git
    pkgs.python310Packages.pip
  ];
}
