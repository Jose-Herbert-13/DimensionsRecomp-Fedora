# Dimensions Recompiled

[Português do Brasil](#fedora-e-português-do-brasil) · [English](#fedora-and-brazilian-portuguese) · [Comandos / Commands](#comandos--commands)

<p align="center">
  A native PC build of LEGO Dimensions, made by statically recompiling the Xbox 360 release.
</p>

<p align="center">
  <a href="https://github.com/NeverCookFirst/DimensionsRecomp/stargazers"><img alt="Stars" src="https://img.shields.io/github/stars/NeverCookFirst/DimensionsRecomp?style=for-the-badge&logo=github"></a>
  <a href="https://github.com/NeverCookFirst/DimensionsRecomp/forks"><img alt="Forks" src="https://img.shields.io/github/forks/NeverCookFirst/DimensionsRecomp?style=for-the-badge&logo=github"></a>
  <a href="https://github.com/NeverCookFirst/DimensionsRecomp/releases/tag/v0.2.0"><img alt="Release" src="https://img.shields.io/github/v/release/NeverCookFirst/DimensionsRecomp?style=for-the-badge&logo=github"></a>
  <a href="https://github.com/NeverCookFirst/DimensionsRecomp/releases"><img alt="Release downloads" src="https://img.shields.io/github/downloads/NeverCookFirst/DimensionsRecomp/total?style=for-the-badge&logo=github"></a>
  <a href="https://github.com/NeverCookFirst/DimensionsRecomp/blob/main/LICENSE"><img alt="License" src="https://img.shields.io/github/license/NeverCookFirst/DimensionsRecomp?style=for-the-badge&logo=github"></a>
</p>

<p align="center">
  <a href="https://github.com/NeverCookFirst/DimensionsRecomp/releases/download/v0.2.0/DimensionsRecompiled-NativeGPU-Setup.exe"><img alt="Download Native GPU 0.2.0" src="https://img.shields.io/badge/Download-Native_GPU_0.2.0-blue?style=for-the-badge"></a>
  <a href="https://github.com/NeverCookFirst/DimensionsRecomp/releases/download/v0.1.38/DimensionsRecompiled-Setup.exe"><img alt="Download latest non-native GPU build 0.1.38" src="https://img.shields.io/badge/Download-Non--Native_GPU_0.1.38-grey?style=for-the-badge"></a>
</p>

<p align="center">
  <a href="PROJECT-HANDOFF.md">My final release and project handoff</a>
 &nbsp;&middot;&nbsp;
  <a href="docs/how-to-mod.md">How to make mods</a>
 &nbsp;&middot;&nbsp;
  <a href="README-dev.md">Build it yourself</a>
 &nbsp;&middot;&nbsp;
  <a href="https://discord.com/invite/PuXpBMFE4P">LEGO Dimensions Discord</a>
</p>

> **Final release.** Native GPU 0.2.0 is the experimental Windows Direct3D 12 edition. The original 0.1.38 build remains available as a separate download.

## Fedora e Português do Brasil

### Tradução PT-BR

Selecione o ZIP `legodimensions-ptbr_by_thedoctordev.zip` ou o `TEXT.CSV` da base TheDoctorDev 1.0.0. O [complemento PT-BR deste fork](tools/ptbr_install.py) é gerado localmente a partir da base e do TU23. A primeira execução baixa o [modelo inglês → português brasileiro](https://argos-net.com/v1/translate-en_pb-1_9.argosmodel) (66 MB) e instala CTranslate2 e SentencePiece em um ambiente Python separado. A tradução roda no computador, preserva as revisões manuais de `missing_strings_ptbr.csv` e mantém os arquivos do jogo fora do Git.

A base TheDoctorDev precisa ser fornecida pelo jogador. O [projeto PT-BR de Ssauntss no GameBanana](https://gamebanana.com/wips/103608) é uma tradução independente para outras plataformas. Use o pacote Xbox 360 indicado acima para reproduzir o complemento.


**Neste fork**

- Build nativo para Fedora x86_64 com Vulkan e SDL3 pelo `Jogar-Fedora`.
- Streaming de arquivos `.DAT` com reserva ordenada de buffers e retirada de conclusões por ID. O runtime POSIX trata esperas alertáveis de 0 ms e prazos menores que 1 ms.
- Watchdog de transição. Após três segundos sem progresso da cena e com uma leitura bloqueada, ele registra o diagnóstico em `game.log` e solicita o salto pela rotina da engine na thread principal quando ela chega ao ponto seguro.
- Monitor Vulkan. Registra em `game.log` operações de apresentação e de saída gráfica do jogo que ficam pendentes por três segundos, com a etapa, a submissão e a idade da última apresentação aceita. O monitor preserva as esperas normais do driver e pode ser desativado com `vulkan_progress_watchdog = false`.
- Conquistas locais em `achievements.json`, com painel em jogo, notificações em PT-BR e EN e som opcional.
- Suporte a mods de tradução PT-BR e ferramenta para revisar lacunas e mesclar complementos. Dumps, traduções e demais assets do jogo ficam locais.

**Instalação automática.** Abra **Jogar Dimensions** no menu de aplicativos e selecione a ISO do seu disco Xbox 360 e o arquivo original do **Title Update 23** (STFS, normalmente sem extensão). Os botões **Pasta** também aceitam conteúdo já extraído. O launcher extrai os arquivos localmente, reutiliza a extração nas próximas execuções, chama o `dnf` para as dependências faltantes e compila o jogo com Vulkan e SDL3. Também aplica o perfil para 4 GB de VRAM e prepara o PT-BR se a base estiver disponível em `temp_mod/`. Os arquivos de origem são lidos diretamente. A extração ocupa espaço adicional e fica junto dos saves e de `instalacao.log`, em `~/.local/share/dimensions-recompiled/` por padrão.

**Referências de terceiros para os arquivos da instalação**

- **Disco Xbox 360.** A ficha do disco WR-2123 mostra a edição que o launcher espera. Use o dump do seu próprio disco. [Ficha no Vimm’s Lair](https://vimm.net/vault/79152)
- **Title Update 23 (obrigatório).** Use o TU23 para o Media ID `72B1DD2A`, normalmente chamado `tu00000003_00000000`. O TU24 pode ter o mesmo nome de arquivo. O launcher verifica a versão pelo hash de `Default.xexp`. [Tópico do TU23 no Digiex](https://digiex.net/threads/lego-dimensions-xbox-360-title-update-23-download-media-id-72b1dd2a.16623/)
- **DLCs (opcionais).** Os pacotes são necessários apenas para as respectivas expansões. Para a atualização do jogo, use o TU23 indicado acima. [Lista dos 30 pacotes no Digiex](https://digiex.net/threads/lego-dimensions-free-dlc.16209/)

Baixe o [RPM do launcher](releases/dimensions-recompiled-launcher-0.1.38-4.fc44.x86_64.rpm) e instale-o com `sudo dnf install ./dimensions-recompiled-launcher-0.1.38-4.fc44.x86_64.rpm` na pasta do arquivo. O pacote já instala **Jogar Dimensions** no menu. Abra o aplicativo e forneça a ISO e o TU23 na primeira configuração. Para fornecer a tradução local com o RPM instalado, execute `dimensions-recompiled --menu --ptbr "/caminho/traducao.zip"`. Para criar o RPM a partir do clone, instale `rpm-build` e execute `./tools/build-fedora-rpm.sh`.

Pelo terminal, use `./Jogar-Fedora --disco "/caminho/disco.iso" --tu23 "/caminho/tu00000003_00000000"`. Passe `--ptbr "/caminho/traducao.zip"` para usar outra base, `--so-instalar` para preparar sem abrir ou `--reconfigurar` para reaplicar a tradução após editar o CSV de revisão indicado pelo launcher. Para adicionar a janela ao menu, execute `./Jogar-Fedora --criar-atalho "${XDG_DATA_HOME:-$HOME/.local/share}/applications/dimensions-recompiled.desktop"`.

Na instalação ou no primeiro uso de uma instalação existente, o launcher pode baixar o instalador oficial 0.1.38 (322 MB) para importar os dois arquivos extras que o Novo Jogo precisa. Se você já tem esse instalador, passe `--instalador-oficial "/caminho/DimensionsRecompiled-Setup.exe"`. O launcher verifica os hashes e extrai os arquivos de dados sem executar o instalador do Windows.

O launcher configura o jogo para 30 FPS a cada inicialização. A taxa real depende da cena e da GPU.

O perfil Vulkan de 4 GB prioriza o modo de apresentação MAILBOX quando a superfície oferece suporte. O limitador Linux usa uma espera monotônica. Dois workers compilam pipelines gráficos em segundo plano, e o cache persistente do driver fica em `cache_root/shaders/vulkan/`, com limite de 64 MiB. Enquanto um pipeline está pendente, o apresentador conserva o último quadro completo, sem compilar um pipeline provisório nesse caminho. Desenhos que escrevem na memória do jogo compilam de forma síncrona. O cache de texturas usa limites de 320/576 MiB, sujeitos ao orçamento informado pelo driver.

No launcher, abra **Controles → Teclado**. Clique na tecla ao lado de uma ação, pressione a combinação que prefere e escolha **Salvar**. Você pode manter teclas alternativas, limpar uma ação ou restaurar o padrão. Em **Controle USB / Bluetooth**, selecione o controle para testar botões, analógicos, gatilhos e vibração. As alterações salvas são carregadas na próxima abertura do jogo.

Abra **Conquistas** no launcher para ver a lista do jogo, os ícones originais e o progresso salvo no computador. Use a busca ou filtre por bloqueadas e desbloqueadas. O jogo lê os ícones na primeira abertura e aceita uma tradução local em `achievements-pt-BR.toml` na pasta de saves. Durante a partida, **F7** abre o painel por padrão. Para mudar a tecla, use **Controles → Teclado → Abrir / fechar conquistas** no launcher.

No launcher, **Toy Pad** abre o jogo com o painel visível. Durante o jogo, pressione **F2** para abrir ou fechar o painel. Arraste uma peça da caixa para um dos sete discos ou selecione um disco e clique na peça. Arraste uma peça entre os discos ou solte-a fora da área do portal para devolvê-la à caixa. **A**, **S** e **D** escolhem esquerda, centro e direita. **1–5** colocam Batman, Gandalf, Wyldstyle, Batmóvel e um disco vazio.

Em **Controles → Teclado → Abrir / fechar Toy Pad**, escolha outra tecla. A aba **Controle USB / Bluetooth** também tem uma opção para definir um botão ou combinação. Veículos e gadgets começam na versão inicial. Quando o jogo grava uma evolução, o Toy Pad atualiza o modelo e mantém as melhorias no mesmo token, salvo em `toypad-tokens/` dentro da pasta de saves. Use **Discos gravados** para recolocar um token criado a partir de um disco vazio.

Busque por nome, mundo ou habilidade e filtre por personagens ou veículos. O launcher reconhece o clone em `../toypad/LD-ToyPad-Emulator/` e usa o catálogo diretamente. Também é possível colocar `charactermap.json` e `tokenmap.json` em `~/.local/share/dimensions-recompiled/toypad-catalog/`. [Catálogo do LD-ToyPad-Emulator](https://github.com/Berny23/LD-ToyPad-Emulator/tree/master/server/json)

O launcher importa os retratos do disco, da atualização e dos DLCs instalados para a pasta local `toypad-game-images/`. Para usar imagens próprias, coloque PNGs de até 256 × 256 com o ID do modelo no nome, como `1.png` para Batman e `1006.png` para o Batmóvel, em `server/images/` no clone ou em `~/.local/share/dimensions-recompiled/toypad-images/`. O painel usa iniciais quando o modelo não tem retrato nos arquivos instalados. Os arquivos ficam locais.

### Instalar DLCs no Fedora

Extraia o ZIP ou 7z que contém seus DLCs. Abra **Jogar Dimensions** e, em **DLCs (opcionais)**, clique em **Pasta** e selecione a pasta com os pacotes STFS. O launcher também procura em subpastas, como `5752084B/00000002`. Mantenha os arquivos com os nomes originais. Na primeira instalação, clique em **Instalar e jogar**. Se o jogo já estiver instalado, clique em **Só instalar DLCs** para importar sem abrir o jogo.

O launcher aceita os pacotes de LEGO Dimensions que já têm licença de uso sem vínculo a uma conta ou console no STFS. Uma vez importado, cada pacote fica em `saves/0000000000000000/5752084B/00000002/` com seus metadados em `Headers/00000002/` dentro da mesma pasta do título. Pacotes já instalados são ignorados. Se houver erro, consulte `instalacao.log` na pasta de dados.

Para importar por terminal em uma instalação existente, execute `./Jogar-Fedora --somente-dlc --dlc "/caminho/da/pasta"`. Com o RPM instalado, substitua `./Jogar-Fedora` por `dimensions-recompiled`.

### Mover uma instalação existente

Feche o jogo e o launcher. Para guardar a instalação em outra pasta, mova o diretório de dados inteiro, que contém o jogo, os saves, os DLCs, os mods e as configurações. Os comandos abaixo usam `~/Documentos/Jogos/LEGO Dimensions` como destino. Troque o valor de `destino` se preferir outra pasta. Escolha um nome que ainda esteja livre.

```bash
(
  set -eu
  origem="${XDG_DATA_HOME:-$HOME/.local/share}/dimensions-recompiled"
  destino="$HOME/Documentos/Jogos/LEGO Dimensions"
  test -d "$origem" && test ! -L "$origem" || exit 1
  test ! -e "$destino" && test ! -L "$destino" || exit 1
  mkdir -p -- "$(dirname -- "$destino")"
  mv -T --no-clobber -- "$origem" "$destino"
  test ! -e "$origem" && test -d "$destino"
  ln -sT -- "$destino" "$origem"
)
```

O link simbólico no caminho original mantém as referências gravadas na configuração. Abra **Jogar Dimensions** pelo mesmo atalho. Para quem está instalando do zero, a pasta padrão continua sendo `~/.local/share/dimensions-recompiled/`.

**Instalação manual**

1. **Compilar.** Instale os pacotes `dnf` do [guia do Fedora](README-dev.md#fedora-linux-x86-64), inicialize os submódulos e aplique o patch do ReXGlue para Vulkan. Compile e instale o SDK. Gere o código com seu próprio dump extraído de Xbox 360 e o Title Update 23. Configure e compile `legodimensions` usando o preset `linux-amd64-release`. O guia também mostra como publicar o `modcli` nativo e criar a cópia `update-mods` do TU23.
2. **Instalar o mod da comunidade.** Copie `temp_mod/LegoDimensions-PTBR` para `mods/` ao lado do executável. Em `legodimensions.toml`, use `user_language = 1` e `user_country = 103` para selecionar o slot americano usado por esse pacote. Ative o mod em **F8** e reinicie. Para os overlays de conquistas em PT-BR, escolha `achievement_locale = 'pt-BR'` ou selecione o idioma em **F4 → Achievements**.
3. **Completar a tradução.** Execute `scan` com o `TEXT.CSV` original do TU23. A ferramenta escreve `temp_mod/missing_strings_ptbr.csv` com as lacunas e os candidatos a revisão, agrupados por franquia, personagem indicado pela chave e contexto. Edite somente `translation_ptbr`. Use `merge` para gerar `mods/LegoDimensions-PTBR-Complemento/`, copie essa pasta para o `mods/` da instalação e ative somente o complemento no **F8**. Ele já contém as traduções reaproveitadas da base e suas correções.

Use a coluna `reasons` para priorizar a revisão. Nomes próprios podem ser iguais nos dois idiomas, e alterações na referência em inglês são sinalizadas para conferência humana. Preserve os tokens TT e as quebras. O merge conserva o cabeçalho, a ordem e as outras colunas do original, normaliza os acentos em NFC e valida o tamanho em bytes. Em uma mesclagem parcial, lacunas sem texto compatível usam o inglês original. `--require-complete` exige revisão de todos os candidatos antes de gerar o mod.

Se o CSV exceder o espaço de armazenamento no `PATCH.DAT`, o launcher mantém as revisões manuais e usa o texto original nas entradas da tradução comunitária que mais aumentam o tamanho, até o arquivo caber. O log informa quantas entradas voltaram ao original. No terminal, `merge --fit-community` aplica esse mesmo ajuste.

A interface nativa usa uma fonte do sistema com cobertura de acentos e cedilha no Fedora. `ui_font` pode apontar para um TTF local. Para voltar ao inglês do jogo, desative o mod em **F8** e reinicie. Menus e legendas do jogo usam as fontes TT do seu dump. Para verificar uma fonte usada nessas telas, exporte seu mapa para JSON com o [FT2tools](https://github.com/TheOneQGuy/FT2tools) e rode `check-font`. Se faltarem glifos, mescle-os numa cópia local da fonte com o FT2tools e coloque a `.FT2` resultante sob `datfiles/<ARQUIVO>/<caminho-interno>` no mod, respeitando o espaço disponível no arquivo de origem. Por fim, confira os acentos dentro do jogo.

## Fedora and Brazilian Portuguese

### Brazilian Portuguese translation

Select the TheDoctorDev 1.0.0 ZIP `legodimensions-ptbr_by_thedoctordev.zip` or its `TEXT.CSV`. The [fork's PT-BR supplement](tools/ptbr_install.py) is generated locally from the base and TU23. The first run downloads the [English to Brazilian Portuguese model](https://argos-net.com/v1/translate-en_pb-1_9.argosmodel) (66 MB) and installs CTranslate2 and SentencePiece in a separate Python environment. Translation runs on the player's computer and preserves manual changes in `missing_strings_ptbr.csv`. Game files stay outside Git.

The player supplies the TheDoctorDev base. [Ssauntss's PT-BR project on GameBanana](https://gamebanana.com/wips/103608) is a separate translation for other platforms. Use the Xbox 360 package described above to reproduce this supplement.


**In this fork**

- Native Fedora x86_64 build with Vulkan and SDL3 through `Jogar-Fedora`.
- `.DAT` streaming reserves buffers in order and retrieves completions by ID. The POSIX runtime handles zero-millisecond alertable waits and sub-millisecond deadlines.
- Transition watchdog. After three seconds without scene progress and with an archive read blocked, it logs diagnostics to `game.log` and requests a skip through the engine routine when the main thread reaches the safe checkpoint.
- Vulkan watchdog. It logs presentation and guest output operations that stay pending for three seconds to `game.log`, including the stage, submission, and time since the last accepted present. It preserves the driver's normal waits and can be disabled with `vulkan_progress_watchdog = false`.
- Local achievements in `achievements.json`, with an in-game overlay, Brazilian Portuguese and English notifications, and optional sound.
- Brazilian Portuguese translation mods and a tool for reviewing missing entries and merging supplemental translations. Game dumps, translations, and other game assets stay local.

**Automatic setup.** Open **Jogar Dimensions** from the application menu and select your Xbox 360 disc ISO and the original **Title Update 23** file (an STFS package, usually with no extension). The **Pasta** buttons also accept extracted folders. The launcher extracts and reuses local copies, uses `dnf` for missing dependencies, and builds the game with Vulkan and SDL3. It applies the 4 GB VRAM profile and prepares the PT-BR mod if the community translation is available in `temp_mod/`. Extraction requires additional disk space. Extracted files, saves, and `instalacao.log` are in `~/.local/share/dimensions-recompiled/` by default.

**Third-party references for the setup files**

- **Xbox 360 disc.** The WR-2123 disc entry identifies the edition expected by the launcher. Use a dump of your own disc. [Vimm’s Lair disc entry](https://vimm.net/vault/79152)
- **Title Update 23 (required).** Use TU23 for Media ID `72B1DD2A`, usually named `tu00000003_00000000`. TU24 can have the same filename. The launcher verifies the version against the hash of `Default.xexp`. [Digiex TU23 thread](https://digiex.net/threads/lego-dimensions-xbox-360-title-update-23-download-media-id-72b1dd2a.16623/)
- **DLC (optional).** The packages are required only for their respective expansions. For the game update, use the TU23 listed above. [Digiex list of 30 packages](https://digiex.net/threads/lego-dimensions-free-dlc.16209/)

Download the [launcher RPM](releases/dimensions-recompiled-launcher-0.1.38-4.fc44.x86_64.rpm) and run `sudo dnf install ./dimensions-recompiled-launcher-0.1.38-4.fc44.x86_64.rpm` from the directory containing it. The package adds **Jogar Dimensions** to the application menu. Open it and provide the ISO and TU23 during first setup. To supply a local translation with the installed RPM, run `dimensions-recompiled --menu --ptbr "/path/to/translation.zip"`. To build the RPM from a clone, install `rpm-build` and run `./tools/build-fedora-rpm.sh`.

For terminal setup, run `./Jogar-Fedora --disco "/path/to/disc.iso" --tu23 "/path/to/tu00000003_00000000"`. Pass `--ptbr "/path/to/translation.zip"` for another base translation, `--so-instalar` to prepare without starting the game, or `--reconfigurar` to reapply the translation after editing the review CSV printed by the launcher. To add the window to the application menu, run `./Jogar-Fedora --criar-atalho "${XDG_DATA_HOME:-$HOME/.local/share}/applications/dimensions-recompiled.desktop"`.

On setup or when first using an existing installation, the launcher may download the official 0.1.38 installer (322 MB) to import the two supplemental files that New Game requires. If you already have the installer, pass `--instalador-oficial "/path/to/DimensionsRecompiled-Setup.exe"`. The launcher verifies the hashes and extracts the data without running the Windows installer.

The launcher sets a 30 FPS target each time it starts the game. The actual frame rate depends on the scene and GPU.

The 4 GB Vulkan profile prefers MAILBOX presentation when the surface supports it. The Linux limiter sleeps against a monotonic deadline. Two workers compile graphics pipelines in the background, and the persistent driver cache lives under `cache_root/shaders/vulkan/` with a 64 MiB limit. The presenter keeps the last complete frame while a pipeline is pending, and this path skips compiling a placeholder pipeline. Draws that write guest memory compile synchronously. The texture cache uses 320/576 MiB limits, subject to the memory budget reported by the driver.

In the launcher, open **Controles → Teclado**. Click the key beside an action, press your preferred key or combination, and select **Salvar**. You can keep alternate bindings, clear an action, or restore defaults. Under **Controle USB / Bluetooth**, select a gamepad to test buttons, sticks, triggers, and vibration. Saved changes take effect the next time you start the game.

Open **Conquistas** in the launcher to browse the original achievements, their icons, and local progress. Use search or filter by locked and unlocked. The game reads the icons on first launch and accepts a local Brazilian Portuguese translation in `achievements-pt-BR.toml` in the saves folder. **F7** opens the in-game overlay by default. Change it under **Controles → Teclado → Abrir / fechar conquistas** in the launcher.

Select **Toy Pad** in the launcher to start the game with the overlay visible. Press **F2** in the game to open or close it. Drag a piece from the toy box to one of the seven discs, or select a disc and click the piece. Drag pieces between discs or drop them outside the portal board to return them to the box. **A**, **S**, and **D** select left, center, and right. **1–5** place Batman, Gandalf, Wyldstyle, the Batmobile, and a blank disc.

Set a different key under **Controles → Teclado → Abrir / fechar Toy Pad** or choose a gamepad button or combination under **Controle USB / Bluetooth**. Vehicles and gadgets start in their base form. When the game writes an upgrade, the Toy Pad updates the model and keeps the upgrades on the same token under `toypad-tokens/` in the save directory. Use **Discos gravados** to place a token the game wrote to a blank disc.

Search by name, world, or ability and filter by characters or vehicles. The launcher reads the catalog from a clone at `../toypad/LD-ToyPad-Emulator/`. You can also place `charactermap.json` and `tokenmap.json` in `~/.local/share/dimensions-recompiled/toypad-catalog/`. [LD-ToyPad-Emulator catalog](https://github.com/Berny23/LD-ToyPad-Emulator/tree/master/server/json)

The launcher imports portraits from the local disc, update, and installed DLC into `toypad-game-images/`. To use your own piece images, name PNGs up to 256 × 256 by model ID, such as `1.png` for Batman and `1006.png` for the Batmobile. Put them in the clone's `server/images/` directory or under `~/.local/share/dimensions-recompiled/toypad-images/`. Pieces use initials when their model has no portrait in the installed data. Image files stay local.

### Install DLC on Fedora

Unpack the ZIP or 7z containing your DLC. Open **Jogar Dimensions** and, under **DLCs (opcionais)**, select **Pasta** and choose the folder containing the original STFS packages. The launcher also searches subfolders such as `5752084B/00000002`. Keep the original filenames. Choose **Instalar e jogar** for a fresh installation or **Só instalar DLCs** to import DLC into an existing installation without starting the game.

The launcher accepts LEGO Dimensions packages with a license already present in the STFS and unbound to an account or console. Imported packages live under `saves/0000000000000000/5752084B/00000002/`, with metadata in `Headers/00000002/` under the same title directory. Previously installed packages are skipped. See `instalacao.log` in the data directory for errors.

To import from a terminal into an existing installation, run `./Jogar-Fedora --somente-dlc --dlc "/path/to/folder"`. With the RPM installed, use `dimensions-recompiled` instead of `./Jogar-Fedora`.

### Move an existing installation

Close the game and launcher. To store an existing installation elsewhere, move the entire data directory, including the game, saves, DLC, mods, and settings. The commands below use `~/Documents/Games/LEGO Dimensions` as the destination. Change `destination` to use a different folder. Choose an unused path.

```bash
(
  set -eu
  source="${XDG_DATA_HOME:-$HOME/.local/share}/dimensions-recompiled"
  destination="$HOME/Documents/Games/LEGO Dimensions"
  test -d "$source" && test ! -L "$source" || exit 1
  test ! -e "$destination" && test ! -L "$destination" || exit 1
  mkdir -p -- "$(dirname -- "$destination")"
  mv -T --no-clobber -- "$source" "$destination"
  test ! -e "$source" && test -d "$destination"
  ln -sT -- "$destination" "$source"
)
```

The symbolic link at the original path keeps the paths saved in the configuration working. Open **Jogar Dimensions** from the same shortcut. First-time installations use `~/.local/share/dimensions-recompiled/` by default.

**Manual setup**

1. **Build.** Install the `dnf` packages in the [Fedora guide](README-dev.md#fedora-linux-x86-64), initialize the submodules, and apply the ReXGlue Vulkan patch. Build and install the SDK. Generate the code from your extracted Xbox 360 disc and Title Update 23, then configure and build `legodimensions` using the `linux-amd64-release` preset. The guide also covers publishing the native `modcli` and making an `update-mods` copy of TU23.
2. **Install the community mod.** Copy `temp_mod/LegoDimensions-PTBR` into `mods/` beside the game executable. Set `user_language = 1` and `user_country = 103` in `legodimensions.toml` to select the American text slot used by this mod. Enable the mod in **F8** and restart. For the achievement overlays, set `achievement_locale = 'pt-BR'` or choose the language under **F4 → Achievements**.
3. **Complete the translation.** Run `scan` using the original TU23 `TEXT.CSV`. It writes `temp_mod/missing_strings_ptbr.csv` with missing entries and review candidates grouped by franchise, character suggested by the label, and context. Edit only `translation_ptbr`. Run `merge` to build `mods/LegoDimensions-PTBR-Complemento/`, copy it into the game's `mods/` folder, and enable just the completed mod in **F8**. It includes the usable base translations and your edits.

Use the `reasons` column to prioritize review. Proper names can match across languages, and changes in the English reference are flagged for human review. Preserve TT tokens and line breaks. The merge keeps the original header, order, and other language columns, normalizes accented text to NFC, and checks the byte size. A partial merge uses the original English where a compatible translation is missing. Pass `--require-complete` to require a review of every candidate before producing the mod.

If the CSV exceeds its slot in `PATCH.DAT`, the launcher keeps manual edits and restores the original text for the community rows that add the most bytes, until the file fits. The log reports how many rows reverted. The command-line equivalent is `merge --fit-community`.

The native interface uses a system font with Portuguese glyph coverage on Fedora. `ui_font` can point to a local TTF. To restore English game text, disable the mod in **F8** and restart. The game's menus and subtitles use TT fonts from your own dump. To check one of those fonts, export its glyph map to JSON with [FT2tools](https://github.com/TheOneQGuy/FT2tools) and run `check-font`. If glyphs are missing, merge them into a local copy with FT2tools and place the resulting `.FT2` under `datfiles/<ARCHIVE>/<internal-path>` in the mod, within the original archive slot size. Check the result in the game.

## Comandos / Commands

Defina `TU23` como a pasta do update original e preserve o valor decimal `z` informado pelo extrator. Set `TU23` to the original update directory and keep the decimal `z` printed by the extractor.

```bash
TU23='/path/to/extracted/TU23'
GAME_DIR="$PWD/rexlego/out/build/linux-amd64-release"
ORIGINAL="$PWD/temp_mod/tu23/TEXT.CSV"
ENTRY_INFO=$("$GAME_DIR/tools/modcli/modcli" extract \
  "$TU23/PATCH.DAT" STUFF/TEXT/TEXT.CSV "$ORIGINAL")
printf '%s\n' "$ENTRY_INFO"
SLOT_BYTES=$(printf '%s\n' "$ENTRY_INFO" | sed -n 's/^entry .* z=\([0-9][0-9]*\) s=.*/\1/p')

python3 tools/ptbr_patch_builder.py scan --original "$ORIGINAL"
# Edite / Edit temp_mod/missing_strings_ptbr.csv, column translation_ptbr.
python3 tools/ptbr_patch_builder.py merge --original "$ORIGINAL" --max-bytes "$SLOT_BYTES"

mkdir -p "$GAME_DIR/mods"
cp -a mods/LegoDimensions-PTBR-Complemento "$GAME_DIR/mods/"
```

Verificação opcional da fonte do jogo / Optional guest font check:

```bash
python3 tools/ptbr_patch_builder.py check-font --font-json temp_mod/menu-font.json \
  --text mods/LegoDimensions-PTBR-Complemento/datfiles/PATCH/STUFF/TEXT/TEXT.CSV
```

Mantenha dumps, traduções, fontes e saídas geradas nas pastas locais ignoradas por Git. Keep dumps, translations, fonts and generated outputs in the local Git-ignored directories.

---

## Why this exists

I started this to answer one question: can a toys-to-life game be recompiled, and
is a native PC port of LEGO Dimensions actually realistic?

The answer is yes, and this is the proof. It boots, plays, saves, loads DLC, and
talks to a Toy Pad, as a normal Windows program.

This is not a claim to be the one correct way to play on PC. Emulation works, and
the emulator projects did the groundwork that made this possible. If
[xenia](https://github.com/xenia-canary/xenia-canary),
[RPCS3](https://github.com/RPCS3/rpcs3), [Cemu](https://github.com/cemu-project/cemu) or [shadPS4](https://github.com/shadps4-emu/shadps4) serves you better, use them. I respect
every project around this game and none of them are competitors.

There is a second reason, and it matters to me more than the first one. I want
this to make someone else want to build something. If it gets one person curious
enough to open a disassembler for the first time, it has already paid for itself.

So, to be blunt about what this is not: it is not a claim on the idea. Nobody's
LEGO Dimensions port is blocked because this one exists. If a team gets together
tomorrow and writes a better one from scratch, without using a single byte of
what is here, that is exactly the outcome I was after and I will say so happily.
Take the idea, ignore the code, do it properly.

And whatever you end up building — respect what other people are working on.

## How Claude was used

I would rather you hear this from me than guess.

> [!WARNING]
> [Claude](https://claude.ai) was used heavily as a development tool. It read
disassembly and file formats with me, and wrote large parts of the runtime glue,
the installer, the mod tooling and this page.

**What it did not do** is decide what to build or judge whether the result was any
good. The goal and the scope were mine. The domain knowledge about this game,
its Toy Pad, its saves and its archives came from years of community work, not
from a model. And above all I played the game. Every "this is broken", "this
feels off" and "this is finally right" came from a person in front of the actual
thing. A model cannot tell you a world failed to load or a cutscene hung. That
loop is what turned something that compiled into something that plays.

If you are skeptical about AI being used this way, that is fair and I will not
argue with you. Judge it by whether it works.

## Install

For Native GPU 0.2.0, use the Native GPU download above, choose a separate folder, and launch `legodimensions.exe`. This edition requires Windows x64 with AVX2 and Direct3D 12. The instructions below also cover the required disc and TU23 inputs.

**No game data is included here.** You bring your own, and the installer checks
that it is the right one before it does anything.

Have ready:

- **The Xbox 360 disc, dumped and extracted.** Dump your disc to an ISO, then
  extract that ISO to a folder with a tool like
  [extract-xiso](https://github.com/XboxDev/extract-xiso) or Xbox Image Browser.
  The installer wants **the folder, not the ISO**. It is right when the folder
  contains `Default.xex` alongside `GAME.DAT` and `GAME.HDR`. Only the original
  release works, and the installer will tell you if yours is a different build.

- **Title Update 23. Not 24, not 22.** The recomp was built from the TU23
  executable and will not run on anything else, so this one is checked by hash
  and a wrong update is refused. Give it either the raw package file, which is
  named `tu00000003_00000000` and has no extension, or a folder holding
  `Default.xexp`, `PATCH.DAT` and `PATCH.HDR`.

- **DLC, optional.** Point the installer at a folder holding your DLC packages
  and it takes all of them at once. Bought a pack later? Run the installer
  again and pick **"Add DLC to an install I already have"** on the first
  screen - it asks only for the packages and the folder you installed into,
  writes nothing else, and leaves your saves, settings and mods alone.

Then just run
[`DimensionsRecompiled-Setup.exe`](https://github.com/NeverCookFirst/DimensionsRecomp/releases/download/v0.1.38/DimensionsRecompiled-Setup.exe)
and follow the wizard. It writes a `README.txt` next to the game with the
hotkeys, settings and save locations.

Updates are handled in game. Turn them off with `F4` &rarr; Online &rarr;
**Check for updates at start**.

## The Toy Pad

Out of the box the installer sets up the
[LEGO Toypad app](https://github.com/harrysof/LegoToypad), which stands in for
the portal and lets you pick figures with a controller.

**Your real Toy Pad works too** - the Wii U, PlayStation 3, PlayStation 4,
Xbox 360 and Xbox One pads are all supported. Windows will not let the game reach the pad on
its own, so swap the driver once with [Zadig](https://zadig.akeo.ie): tick
Options, List All Devices, pick your pad and check its USB ID before you change
anything:

| In the list | USB ID | Pad |
|---|---|---|
| `LEGO READER V2.10` | `0E6F 0241` | Wii U / PS3 / PS4 |
| `LEGO(R) DIMENSIONS(TM)` | `24C6 FA01` | Xbox 360 |
| `LEGO(R) DIMENSIONS(TM)` | `0E6F 0141` | Xbox One |

Choose `libusb-win32` and press **Install Driver** (on a pad Windows already has
a driver for the button reads Replace Driver - same step). Then in game press
`F4`, open Toy Pad, untick **Emulated Toy Pad** and restart. The pad lights up and
real figures work.

> [!NOTE]
> The Xbox 360 pad shows up in Device Manager as "Driver is unavailable" until
> you do this. That is expected - Windows ships no driver for it at all. The
> Xbox One pad is the opposite: Windows grabs it as an Xbox controller, so the
> two share a name in Zadig - tell them apart by the USB ID.
>
> The Xbox One pad speaks a different protocol (GIP) and goes quiet if it is
> poked the wrong way. If the game reports no portal after a driver swap or a
> previous session, unplug the pad and plug it back in. Support for it was
> worked out and tested on real hardware by Amirust.

To hand the pad back to Windows later, uninstall that driver in Device Manager.

The game can also start and stop the companion app for you: `F4` &rarr; Toy Pad
&rarr; **Open the Toy Pad app with the game**. It launches with the game and closes with it, and
an app you started yourself is left alone.

## Controls

Any XInput pad works, and so does the keyboard, with no setting to find first:

| Keyboard | Controller |
|---|---|
| `WASD` | left stick |
| arrows | right stick |
| `J` `K` `H` `U` | A B X Y |
| `E` `Q` | LB RB |
| `I` `O` | LT RT |
| `Enter` or `Esc` | START |
| `=` | BACK |

BACK sat on `Backspace` until 0.1.13 and kept firing by accident; it moved to
`=`, and anyone who had rebound it keeps their own binding.

Every bind is editable in `F4` under Keyboard bindings, with **Rebind**, **Reset**
and **Clear** on each line. Keyboard and pad are live at the same time. Mouse
look exists but is off by default: Controls &rarr; **Mouse moves the camera**.

## Settings

`F4` opens the settings. Since 0.1.17 they are arranged for people rather than
for the code: **Display**, **Performance**, **Graphics**, **Audio**, **Controls**,
**Keyboard bindings**, **Shortcuts**, **Toy Pad**, **Mods and fixes**, **Online**.
Hover a line for what it does; an orange label means it takes effect after a
restart. Everything technical is still there under **Advanced**, by its raw
name - that is what a bug report may ask you to change.

Performance holds what actually costs frame rate: **Resolution scale**, the
**Output resolution cap**, **Anisotropic filtering** and **Depth of field
blur**. The last one is new: the game has no switch of its own, so the recomp
drops that render pass entirely when it is off - a sharper picture and a little
less GPU work.

## The cheat menu

`Del` opens a memory scanner built into the game - the same idea as Cheat
Engine, without needing Cheat Engine.

Pick a value type, type the number you can see on screen, **First scan**, then
change it in game and **Next scan =** until a few addresses are left. Click one
and **Write once** or **Freeze** it. If the number is not shown anywhere, start
from **Unknown value** and narrow down with Increased / Decreased / Changed /
Unchanged. Scans run on their own thread, so the game keeps moving while they
work, and candidates are held as a bitmap rather than a capped list, so an
unknown-value hunt actually converges.

**Save as cheat** stores an address under a name in `cheats_5752084B.txt` beside
the game and re-applies it on every launch, only while its tick box is on.

Cheat Engine itself still works, and [docs/cheat-engine.md](docs/cheat-engine.md)
explains the two things that otherwise make it look broken: guest memory is a
file mapping, so `MEM_MAPPED` scanning has to be switched on, and every value is
big-endian. Ready-made big-endian types for it are in
[tools/cheatengine](tools/cheatengine). The console command `membase` prints
where guest memory landed for the current run and converts addresses either way.

## Languages

The game ships its official translations, and the recomp picks one the way the
console did, with a language ID. Set `user_language` in `legodimensions.toml`
while the game is closed, or find it in `F4` under Advanced / Kernel:

```toml
user_language = 4   # French
```

Some translations share a language ID and are told apart by the country instead,
so `user_country` picks between them. Both Spanish translations sit on one ID,
and French may behave the same way.

```toml
user_language = 5    # Spanish
user_country  = 71   # ... as spoken in Mexico
```

<table>
<tr><td>

| `user_language` | Language |
|---|---|
| 1 | English (default) |
| 3 | German |
| 4 | French |
| 5 | Spanish |
| 6 | Italian |
| - | Russian |

</td><td>

| `user_country` | Country |
|---|---|
| 103 | USA (default) |
| 31 | Spain |
| 71 | Mexico |
| 34 | France |
| 16 | Canada |

</td></tr>
</table>

> [!NOTE]
> Russian is not one of the official languages. It exists as a community
> translation, shipped as a **mod** that replaces the English column. The one
> the installer offers since 0.1.17 is by **koctr113**; the first translation,
> which earlier releases shipped, was made by
> [maickdelaia](https://boosty.to/lego_dimensions_ru).

## This is a beta build. Expect bugs.
> [!CAUTION]
> It is playable, but it is not a finished port. Crashes, freezes, broken
graphics and lost audio still happen, and finding them is why it is public.
How well it runs varies by machine, because the graphics path still has to
translate what the Xbox 360 GPU was asked to do.

Known issues:

- **Random freeze in some levels** (seen most in the LEGO Movie world): the
  picture stops, the music keeps playing. Two game threads end up waiting on
  each other. Being worked on; if it happens to you, attach the `hang-*.dmp`
  the game writes next to the exe to your issue.
- **Stutter when a level or cutscene loads**, settling after about half a
  minute. It comes from how GPU data is synced back during those scenes. A
  faster way exists but broke geometry on AMD cards, so it is off for now.
- **Mods can break abilities.** With several characters out at once, some mods
  have stopped characters from using gadgets and ranged attacks. Turn mods off
  in `F8` before reporting gameplay bugs.
- Starting a **new save** and quitting before the opening cutscenes finish can
  leave a save that will not load. Play until you are walking around first.
- **60 FPS** is an unlock the original never ran at, and most remaining bugs
  live there. Set Performance &rarr; **Frame rate target** to 30 in `F4` before
  reporting anything odd.
- Some scenes render with **wrong colours or missing effects** (darker
  lighting in parts of the Simpsons and Ghostbusters worlds, for one).
- **Lag with AMD FSR 1 or CAS selected.** On weaker GPUs the upscaling
  filter itself can cost frames. If the game stutters, set `F4` &rarr;
  Graphics &rarr; **Upscaling filter** to **Bilinear (fastest)**.
- **Windows on ARM** (Snapdragon laptops, Surface Pro 11) is not supported:
  the game starts but shows a black screen.
- **Screen tearing.** The `vsync` setting never controlled it - despite the
  name, it only paces the emulated console - so it is now locked off and greyed
  out of `F4` rather than left there to be tried. Stopping the tearing properly
  needs deeper changes to how finished frames reach the screen; until then, your
  driver's own vertical sync or a frame limiter is the workaround.
- The **Vulkan** backend is a work in progress. Direct3D 12 is the working one
  and stays the default. See below if you want to try Vulkan anyway.
- Not every code path has been visited, so an unexplored corner can still hit a
  hard stop rather than a graphical glitch.

## Vulkan, if you want to try it

> [!WARNING]
> Vulkan is **not** ready, and this release does not make it ready. What
> changed is that it draws the world instead of a white screen. Everything
> else that was unstable about it still is: expect crashes, missing effects,
> and performance that has had no attention at all. Direct3D 12 remains the
> default and the one to report bugs against.

Set `gpu_backend` to `vulkan` in `legodimensions.toml` next to the game.

What was wrong: a texture-fetch path multiplied 16-bit samples by 65535 and
blew entire worlds out to flat white with the HUD still drawn on top. That
branch is now switched off, so colours come out correct - but **darker than
intended**, because the scaling it was meant to do is simply not happening
yet. Making it correct rather than absent is the actual fix, and it is not in
this release.

Put plainly: Vulkan went from unusable to *look at it and see*. That is all.

## What is planned

Roughly in the order I want to get to it. No dates.

- **GPU recompilation - in progress now.** Graphics is the one part still
  done the emulator way: the game's draw calls are translated while it runs.
  A native Direct3D 12 renderer is being built that does to them what was
  already done to the CPU code - shaders translated ahead of time, and the
  game's draw calls going straight to the PC GPU instead of through an
  emulated Xbox 360 one. That is where the remaining performance and most of
  the visual bugs are. It already draws frames in development builds, but it
  is not in releases yet and there is no date. Until it lands, bug fixes keep
  shipping on the current renderer.
- **Fixing the crashes that keep coming back.** A handful of them are
  reproducible and hit a lot of people, so they matter more than anything new.
- **Real Toy Pad auto-detect.** Plug a real portal in and the game finds it
  and switches over by itself, without changing settings by hand.
- **Settings inside the game.** The game's own options menu gets the port's
  settings (graphics, frame rate, Toy Pad, updates), so `F4` is no longer the
  only way in.
- **Switching language while playing**, without a restart.
- **A launcher before the first start**, like the PC ports of Sony games:
  pick resolution, graphics quality, controller and language, check the game
  files, then play.
- **UI fixes, and layouts for other gamepads.** Right now the button prompts
  assume an Xbox pad. PlayStation, Switch and generic controllers should show
  their own.
- **Updating the Discord Rich Presence** so it shows more than a static line.

> [!IMPORTANT]
> **This project needs people.** It is one person plus a lot of community
knowledge, and that is not enough for what is left. If you know graphics work,
profiling, or Xbox 360 internals, and you actually care about this game running
well, the optimisation work is wide open and I would genuinely welcome the help.
Come say hello in the [Discord](https://discord.com/invite/PuXpBMFE4P) or open an
issue.

## What "recompiled" means here

There is no emulator running underneath, and that is the point.

The Xbox 360 executable is PowerPC code. A tool translates it to C++ once, ahead
of time, and a normal compiler turns that into a native x86-64 Windows program.
Your CPU runs real x86 instructions. Nothing is interpreted at runtime.

What could not simply be translated is everything the game asked the console for:

| Part | How it works here |
|---|---|
| Game code (CPU) | Statically recompiled to native x86-64. No emulation. |
| Graphics | The Xbox 360 GPU command stream is translated at runtime to Direct3D 12. Inherited from emulator work, and where most visual bugs still are. |
| Kernel, saves, achievements, DLC | Reimplemented as host functions. Saves are real files. |
| Audio, input, windowing | Native. Any XInput controller, plus keyboard and mouse. |
| Toy Pad | A companion app over localhost, or a real portal over USB. |

The runtime providing all of that is the
[ReXGlue SDK](https://github.com/rexglue/rexglue-sdk), which derives from
[xenia](https://github.com/xenia-canary/xenia-canary). So: the CPU side is a
port, the graphics side still stands on emulator research. Saying that plainly is
more useful than overselling it.

The SDK needed changes to run this game, and they are not in this repository.
They are in a fork — [NeverCookFirst/rexglue-sdk](https://github.com/NeverCookFirst/rexglue-sdk),
branch `toypad-ui` — along with the Toy Pad work, the input handling and several
crash fixes. Every release is built from that branch, so that is the SDK to use
if you want to reproduce one.

Because there is no interpreter tax, it can run at 60 FPS and use modern
upscaling (FSR 1 and CAS) and higher internal resolutions.

## Tested on, and size

Everything was developed and tested on one machine: Ryzen 7 5700X3D, RTX 4060,
32 GB RAM, Windows 11, 1080p. A mid range desktop, not a high end one.

**That is the only machine this has been properly tested on, so I cannot promise
stable performance on any device, including that one.** This is a public beta.


As for now, game is playable on Steam Deck through Proton, native port is not coming soon.

> [!TIP]
> Minimum: a 64-bit CPU with SSE4.2 (Intel Nehalem / AMD Bulldozer, roughly
2009, and newer) and a Direct3D 12 GPU at feature level 11_0.

> [!NOTE]
> **Recommended** for a smooth 60 FPS at 1080p:
> - **GPU:** NVIDIA RTX 3060 / AMD RX 6600 class or better (any RTX 30xx/40xx is fine)
> - **CPU:** 6 cores or more, released 2018 or later (Ryzen 5 3600 / Intel Core i5-9600K or newer)
> - **RAM:** 16 GB (DDR4 or newer)
> - **OS:** Windows 10 or 11, 64-bit

> [!WARNING]
> **Low-end PCs and AMD graphics cards are a known problem right now.**
> Meeting the minimum means the game starts, not that it runs well: on weaker
> machines (older CPUs, integrated graphics, handhelds) expect low frame rates
> and stutter. AMD cards have their own set of issues, from black or missing
> world geometry to graphical glitches that NVIDIA cards do not show. I am doing
> my best to get both playable, but for now there is **no ETA** for when that
> will be fixed. If you are on either, reports with a `game.log` help a lot.

<details>
<summary><b>Why the CPU floor changed in 0.1.30</b></summary>

Up to 0.1.29 the game executable was built with `-march=x86-64-v3` (AVX2, BMI2,
FMA), so on any CPU older than Haswell / Zen 1 it closed at startup without an
error. From 0.1.30 everything - the game, the recompiled code and the runtime
libraries - is built for `x86-64-v2`, which only needs SSE4.2 and POPCNT. The
game is limited by the GPU far more than the CPU, so this was not worth locking
people out over.

To build for a newer baseline yourself, pass
`-DLEGODIMENSIONS_X86_BASELINE=x86-64-v3` (and the same to the SDK as
`-DREXGLUE_X86_BASELINE`) when configuring; see
[`rexlego/CMakeLists.txt`](rexlego/CMakeLists.txt).

</details>

> [!TIP]
> **Laptops with an Nvidia GPU**: if the frame rate is far worse than your
  hardware should manage, the game is probably running on your integrated
  graphics. With the GPU left on *auto-select*, the driver hands it the
  integrated chip instead of your dedicated card. Fix it in **Nvidia Control
  Panel** -> *Manage 3D settings* -> *Program Settings*: add
  `legodimensions.exe` and set *Preferred graphics processor* to
  *High-performance NVIDIA processor*. On AMD the same setting is *AMD Software*
>
> Thanks to the players who worked this one out and reported it!

| Installed | Size |
|---|---|
| Base game plus Title Update 23 | about 9 GB |
| All 30 DLC packages | about 15 GB more |
| **Everything** | **about 24 GB** |

## Reporting a bug

Open an [issue](https://github.com/NeverCookFirst/DimensionsRecomp/issues/new/choose).
The template asks for the few things that actually help: `game.log`, your
frame rate target, and your GPU. Since 0.1.17 a crash writes which function it
died in and who called it into the log, so the log alone is usually enough.

---

## Thanks

- **[Unleashed Recompiled](https://github.com/hedge-dev/UnleashedRecomp)**, first
  and above all. This project exists because of how much I loved what they did.
  Seeing a console game turned into a real native PC build is what made me ask
  whether LEGO Dimensions could be next.
- **[ReXGlue](https://github.com/rexglue/rexglue-sdk)**, right after them. It is
  the toolkit that does the actual recompiling and provides the runtime this
  game sits on. Without it there would have been nothing to try in the first
  place.
- **The [LEGO Dimensions Discord](https://discord.com/invite/PuXpBMFE4P)**, for
  years of accumulated knowledge about this game and for encouraging every one of
  these experiments instead of dismissing them.
- **[harrysof](https://github.com/harrysof)**, for the
  [LEGO Toypad app](https://github.com/harrysof/LegoToypad) and the Toy Pad
  protocol work everything portal related here builds on.
- **[xenia](https://github.com/xenia-canary/xenia-canary)**, whose research into
  the Xbox 360 GPU makes the graphics side possible at all.
- **[connorh315](https://github.com/connorh315)**, for
  [BrickVault](https://github.com/connorh315/BrickVault) and for answering a
  pile of format questions in detail. The DFLT decompressor that lets our tools
  read the game's compressed archives is his work, used with his permission,
  and his notes on the PS4 build settled in one afternoon a question we had
  been circling for weeks.
- Everyone who tested a broken build or said it was a good idea before it
  obviously was one.

## Related repositories

| Repository | What it is |
|---|---|
| [rexglue-sdk](https://github.com/NeverCookFirst/rexglue-sdk) (branch `toypad-ui`) | The runtime fork the releases are built from |
| [DimensionsModLoader](https://github.com/NeverCookFirst/DimensionsModLoader) | Mod manager that injects files into the game's DAT archives |
| [DimensionsSaveConverter](https://github.com/NeverCookFirst/DimensionsSaveConverter) | Converts saves between console versions |
| [Xenia-Seamless-Toypad-Build](https://github.com/NeverCookFirst/Xenia-Seamless-Toypad-Build) | xenia fork with a built in emulated Toy Pad |
| [RPCS3-Seamless-Toypad-Build](https://github.com/NeverCookFirst/RPCS3-Seamless-Toypad-Build) | The same idea for the PS3 version |
| [shadPS4-Seamless-Toypad-Bridge](https://github.com/NeverCookFirst/shadPS4-Seamless-Toypad-Bridge) | Toy Pad bridge for the PS4 version |

## Antivirus

The installer is one big unsigned executable that unpacks a payload into your
game folder, which is exactly the shape heuristic scanners and SmartScreen do
not like. It comes back clean:
[VirusTotal scan](https://www.virustotal.com/gui/file/51b2d3a33affa5e22d75d0a9501c390653966f1364de17547943148f6929df10?nocache=1).

Windows will still put up **"Windows protected your PC"** the first time you run
it. That is normal for anything unsigned. Click **More info**, then **Run
anyway**.

## Licence and the legal bit

The code here is MIT licensed, see [LICENSE](LICENSE). That covers what I wrote.
It does not cover LEGO Dimensions or any of its data. Bring your own game.

Not affiliated with or endorsed by LEGO, TT Games or Warner Bros.

**There are no donations.** Nothing here is sold, and nobody should be asking you
for money for it.

Built by [NeverCookFirst](https://github.com/NeverCookFirst), logo by [c0mpadre](https://discord.com/users/724591495125925920).
