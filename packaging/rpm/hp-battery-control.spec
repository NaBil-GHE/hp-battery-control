# Not yet built or tested. Writing the profile is refused on Fedora and openSUSE kernels.
Name:           hp-battery-control
Version:        2.0.0
Release:        1
Summary:        Battery monitor and HP battery health profile control
License:        LicenseRef-unlicensed
URL:            https://github.com/NaBil-GHE/hp-battery-control
Source0:        %{url}/archive/refs/tags/v2.tar.gz
BuildArch:      noarch
Requires:       python3 polkit plasma-workspace kf6-kirigami plasma5support
Recommends:     libnotify

%description
Shows battery status and history, and changes the HP Battery Health Manager
setting on kernels verified to be safe for it.

%prep
%autosetup -n %{name}-2

%install
DESTDIR=%{buildroot} PREFIX=%{_prefix} sh install.sh --stage

%files
%{_prefix}/libexec/hp-battery-control
%{_prefix}/lib/hp-battery-control
%{_datadir}/polkit-1/actions/io.github.nabil-ghe.hp-battery-control.policy
%{_datadir}/icons/hicolor/scalable/apps/hp-battery-control.svg
%{_datadir}/plasma/plasmoids/nabil.ember.battery
%{_datadir}/applications/nabil.ember.battery.desktop
