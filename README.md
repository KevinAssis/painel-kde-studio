# Painel KDE

Crie, combine e salve layouts do KDE Plasma sem reconstruir o desktop a cada mudança. O Painel KDE inclui 14 perfis, captura ajustes feitos diretamente no Plasma e pode alternar papéis de parede com pesos por pasta. Os perfis usam o compositor e os widgets da sessão KDE. O editor pode ser fechado depois de aplicar um perfil.

## Requisitos

- KDE Plasma 6 em uma sessão Wayland com o Plasma Shell gerenciado pelo systemd de usuário.
- Python 3 com PyQt6 e Pillow.
- Utilitário `qdbus` do Qt 6, ferramentas de configuração do KDE Frameworks 6 e `xdg-user-dir`.

Os perfis nativos usam os componentes do Plasma. **Krema**, **Ghostty**, **Konsole**, **Dolphin** e **Kvantum** são opcionais. Instale os que usa ou escolha um perfil nativo, como **Horizonte**, **Margem** ou **Estação**.

## Instalação

Instale as dependências em uma sessão Plasma 6. Os comandos abaixo pressupõem que o desktop KDE já está instalado.

### Arch Linux, EndeavourOS e Manjaro

```sh
sudo pacman -S --needed python-pyqt6 python-pillow qt6-tools xdg-user-dirs
```

Para os temas de aplicativos, instale os componentes desejados dos repositórios. O Krema pode ser instalado pelo AUR.

```sh
sudo pacman -S --needed konsole dolphin kvantum ghostty
paru -S --needed krema
```

### Debian 13 e Kubuntu com Plasma 6

```sh
sudo apt install python3-pyqt6 python3-pil qdbus-qt6 xdg-user-dirs
```

Para integrar o Konsole e o Dolphin translúcido, instale também `konsole`, `dolphin`, `qt-style-kvantum` e `qt-style-kvantum-themes`. A disponibilidade do Ghostty e do Krema varia com a versão da distribuição. [Pacotes do Debian](https://packages.debian.org/trixie/plasma-workspace), [pacotes do Ubuntu](https://packages.ubuntu.com/resolute/plasma-workspace)

### Fedora KDE Plasma Desktop

```sh
sudo dnf install python3-pyqt6 python3-pillow qt6-qttools xdg-user-dirs
```

Os componentes opcionais incluem `konsole`, `dolphin` e `kvantum`. [PyQt6](https://packages.fedoraproject.org/pkgs/python-pyqt6/python3-pyqt6/), [Qt Tools](https://packages.fedoraproject.org/pkgs/qt6-qttools/qt6-qttools/), [Kvantum](https://packages.fedoraproject.org/pkgs/kvantum/kvantum/)

### Outras distribuições com Plasma 6

Instale as dependências da seção **Requisitos** pelo gerenciador da distribuição. O editor reconhece os nomes `qdbus6` e `qdbus-qt6` e as instalações padrão do Qt 6 em `/usr/lib` e `/usr/lib64`. Consulte as instruções do [Ghostty](https://ghostty.org/docs/install) e do [Krema](https://github.com/isac322/krema) para integrações extras.

### Instalar e abrir o editor

Na pasta do projeto clonado ou extraído, execute como usuário comum.

```sh
./instalar.sh
```

Procure **Painel KDE** no menu de aplicativos ou no KRunner. O instalador registra o editor e as unidades systemd para o usuário atual. Para testar a partir da pasta do projeto, também é possível executar `python3 painel.py`. Execute o instalador novamente após atualizar os arquivos.

## Usar e criar perfis

1. Selecione um perfil e confira a prévia. **Horizonte** combina uma barra superior com um dock nativo. **Margem** usa uma faixa lateral. **Estação** tem uma barra inferior rente à borda. Com o Krema instalado, **Maré de Vidro** oferece um dock que amplia o ícone sob o ponteiro, e **Órbita** recolhe os painéis para dar espaço às janelas.
2. Combine **Paleta** e **Copiar layout**. Na área **Painéis e docks**, ajuste posição, tamanho, alinhamento, visibilidade, opacidade e ordem dos widgets. Em **Dock, aplicativos e janelas**, configure as integrações disponíveis.
3. Clique em **Aplicar ao Plasma**. A opção **Substituir painéis da tela principal** troca o layout dessa tela. **Desfazer aplicação** recupera a configuração anterior e reinicia o Plasma Shell.
4. Use **Novo a partir deste** e **Salvar nos meus perfis** para guardar uma variação. **Importar** e **Exportar** usam JSON. Os widgets precisam estar instalados na máquina de destino. Papéis de parede escolhidos no editor são referenciados pelo caminho do arquivo.

Para aproveitar alterações feitas nos controles nativos do KDE, use **Salvar layout atual do KDE**. A captura inclui os painéis da tela principal, a ordem dos widgets e as configurações individuais que o Plasma expõe. Ela também registra o dock Krema gerenciado pelo editor. Selecione um perfil pessoal e mantenha o mesmo nome para atualizá-lo ou informe outro nome para salvar uma cópia.

## Rotação de papéis de parede

Em **Rotação de imagens**, adicione as pastas desejadas, escolha se deseja percorrer subpastas e defina o intervalo em minutos. **Contar imagens** mostra o total por pasta. **Equilibrar pastas** sugere pesos que aproximam seus totais de exibições.

Cada imagem aparece exatamente o número de vezes indicado pelo peso da pasta a cada ciclo. Com três imagens de pesos 1, 2 e 3, a fila tem seis exibições. A ordem evita repetições consecutivas da mesma pasta sempre que a distribuição permite. Em pastas sobrepostas, vale o peso da mais específica. Também é possível ignorar arquivos de conteúdo idêntico, preservando os originais.

A fila e sua posição persistem ao reiniciar o serviço. Alterações de pasta ou peso iniciam um ciclo novo. **Próxima imagem** avança sem criar outra fila. Ative **Iniciar com o sistema** ou use o terminal.

```sh
systemctl --user enable --now painel-kde-rotacao.service
journalctl --user -u painel-kde-rotacao.service -f
```

**Paleta do papel de parede** pode atualizar o destaque e as barras de título ou estender o tom às superfícies que usam as cores do Plasma, incluindo o launcher. A rotação preserva o estilo do Plasma, os efeitos do painel e a decoração das janelas. Estilos com cores próprias, como Oxygen, mantêm essas cores na barra enquanto os aplicativos compatíveis acompanham a paleta. Ajuste a intensidade, inclua o Ghostty se desejar ou escolha **Fixa do perfil** para recuperar a aparência anterior. [Cores do Plasma](https://docs.kde.org/stable_kf6/en/plasma-workspace/kcontrol/colors/)

Para escolher as prioridades de um perfil, abra **Dock, aplicativos e janelas › Rotação de cores**. Destaques e seleções, superfícies de janelas e do launcher, barras de título e Ghostty podem seguir a regra global, manter as cores do tema ou usar a cor do papel de parede. As escolhas passam a valer em **Aplicar ao Plasma**. Use **Salvar nos meus perfis** para reutilizá-las. Por exemplo, mantenha os destaques âmbar do Arcade e deixe as superfícies compatíveis acompanharem a imagem.

## Diagnóstico

- Se o editor abrir mas a aplicação falhar, confirme que a sessão atual usa Plasma 6 em Wayland e que a unidade `plasma-plasmashell.service` está ativa no gerenciador systemd de usuário.
- Se o perfil precisar de um componente opcional, instale a dependência indicada ou desative a integração e escolha um esquema de cores disponível.
- Se a rotação estiver parada, confira o estado da unidade e seu diário com os comandos acima. Quando ativada, a rotação inicia com a sessão do Plasma e encerra ao sair dela.

Os perfis salvos, as configurações da rotação e os caminhos das imagens ficam nos diretórios XDG do usuário. O instalador e o repositório distribuem somente o código e os perfis de exemplo.

## Desenvolvimento

```sh
python3 -m unittest discover -s tests
```
