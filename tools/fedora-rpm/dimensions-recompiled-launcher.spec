%global debug_package %{nil}

Name:           dimensions-recompiled-launcher
Version:        %{launcher_version}
Release:        4%{?dist}
Summary:        Fedora setup and launcher for Dimensions Recompiled
License:        MIT
Source0:        %{name}-%{version}.tar.gz
ExclusiveArch:  x86_64

Requires:       bash
Requires:       python3 >= 3.11
Requires:       python3-pip
Requires:       python3-gobject
Requires:       python3-cairo
Requires:       gtk4
Requires:       zenity
Requires:       polkit
Requires:       vulkan-loader

%description
Installs the Dimensions Recompiled launcher and a desktop entry. The first
launch imports a local Xbox 360 disc ISO and Title Update 23, then builds the
native game for the current user. The launcher can also import optional DLC.
Game data and the generated executable are stored in the user's data directory.

%prep
%autosetup

%build

%install
install -d "%{buildroot}%{_libexecdir}/dimensions-recompiled"
cp -a Jogar-Fedora DimensionsModManager-CLI rexlego rexlego-installer tools \
    "%{buildroot}%{_libexecdir}/dimensions-recompiled/"
install -d "%{buildroot}%{_bindir}"
printf '#!/bin/sh\nexec "%s" "$@"\n' "%{_libexecdir}/dimensions-recompiled/Jogar-Fedora" \
    > "%{buildroot}%{_bindir}/dimensions-recompiled"
chmod 755 "%{buildroot}%{_bindir}/dimensions-recompiled"
install -Dpm 644 dimensions-recompiled.desktop \
    "%{buildroot}%{_datadir}/applications/dimensions-recompiled.desktop"

%files
%license LICENSE
%doc README.md
%{_bindir}/dimensions-recompiled
%{_datadir}/applications/dimensions-recompiled.desktop
%{_libexecdir}/dimensions-recompiled
