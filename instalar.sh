#!/bin/sh
set -eu
if [ "$#" -ne 0 ]; then
    printf '%s\n' 'Uso: ./instalar.sh' >&2
    exit 2
fi
cd -- "$(dirname -- "$0")"

data_dir=${XDG_DATA_HOME:-"$HOME/.local/share"}
app_dir="$data_dir/painel-kde/app"
applications="$data_dir/applications"
install -d "$app_dir" "$applications"
install -m 0644 painel.py plasma.py presets.py plasma-layout.js plasma-capture.js workstation.py \
    rotacao.py rotacao_ui.py integracoes_ui.py paleta.py terminal.py "$app_dir/"
config_dir=${XDG_CONFIG_HOME:-"$HOME/.config"}
install -d "$HOME/.local/lib/painel-kde" "$config_dir/systemd/user"
install -m 0644 rotacao.py plasma.py presets.py workstation.py paleta.py terminal.py "$HOME/.local/lib/painel-kde/"
install -m 0644 sync/painel-kde-rotacao.service sync/painel-kde-krema.service "$config_dir/systemd/user/"
desktop="$applications/br.com.painelkde.Studio.desktop"
exec_path=$(printf '%s' "$app_dir/painel.py" | sed 's/[\\`"$]/\\&/g; s/%/%%/g')
cat > "$desktop" <<DESKTOP
[Desktop Entry]
Type=Application
Name=Painel KDE
Comment=Crie e aplique perfis de desktop no Plasma 6
Exec=/usr/bin/python3 "$exec_path"
Icon=preferences-desktop-theme
Terminal=false
Categories=Settings;DesktopSettings;
StartupNotify=true
DESKTOP

runtime_dir=${XDG_RUNTIME_DIR:-"/run/user/$(id -u)"}
if [ -S "$runtime_dir/systemd/private" ]; then
    rotation_service=painel-kde-rotacao.service
    if [ -L "$config_dir/systemd/user/default.target.wants/$rotation_service" ]; then
        systemctl --user reenable --no-reload "$rotation_service"
    fi
    systemctl --user daemon-reload
    systemctl --user try-restart "$rotation_service"
fi
printf '%s\n' 'Abra Painel KDE no menu de aplicativos ou pelo KRunner.'
