<div align="center">

# Waydroid Gaming

[![Release](https://img.shields.io/badge/Release-v1.0-A855F7?style=for-the-badge)](#)

</div>

---

<details>
<summary id="español"><strong>🇪🇸 Español</strong></summary>

### 1. Guía Rápida de Usuario

1. **Primer inicio (Setup) e interfaz Android:**
   - Abre **Waydroid Gaming** (`waydroid-gaming`). Si no tienes ningún contenedor de Waydroid instalado todavía, se abrirá primero la ventana del instalador para configurar el contenedor Android (VANILLA o GAPPS) y el traductor ARM local (`libhoudini` recomendado para juegos como *Free Fire*, `libndk`, o nativo `x86`):

   <p align="center">
     <img src="https://benjaminduarte.lat/static/uploads/galeria/waydroid-gaming-7.webp?v=1798593994" alt="Ventana inicial del instalador Waydroid Gaming sin contenedor instalado" width="560" loading="lazy">
   </p>

   - El lanzador oculta automáticamente los accesos directos originales de Waydroid y limpia de forma continua cualquier `.desktop` que Android intente crear en `~/.local/share/applications` al instalar o descargar apps, dejando únicamente **Waydroid Gaming** en tu menú de aplicaciones. Una vez iniciado, verás la ventana principal con Android/LineageOS y la barra lateral de herramientas:
   - **Idioma de Android:** el botón de idioma en la barra lateral cambia únicamente el idioma de la interfaz de **Waydroid Gaming**; el idioma del sistema Android se cambia directamente desde **Android** (*Settings* / *Ajustes* → *System* → *Languages & input* → *Languages*).

   <p align="center">
     <img src="https://benjaminduarte.lat/static/uploads/galeria/waydroid-gaming-3.webp?v=1798590622" alt="Waydroid Gaming en el menú de Android/LineageOS" width="680" loading="lazy">
   </p>

2. **Resoluciones (`16:9`, `21:9` y `4:3`):**
   - Pulsa **`RES`** en la barra lateral derecha para cambiar entre **16:9**, **21:9** y **4:3** (`540p` a `2160p`, máximo fijo de `60 FPS`).
   - La detección de tamaño del monitor lee el modo activo real del monitor (`Mutter DisplayConfig` / `/sys/class/drm`) para evitar falsos recortes cuando usas escalado fraccional.

   <p align="center">
     <img src="https://benjaminduarte.lat/static/uploads/galeria/waydroid-gaming-2.webp?v=1798590466" alt="Free Fire ejecutándose en ventana dentro de Waydroid Gaming" width="680" loading="lazy">
   </p>

3. **Keymapper y Perfiles `.json`:**
   - Pulsa **`KM`** en la barra lateral derecha para abrir el editor.
   - Puedes crear, renombrar, cambiar y eliminar **1 o más perfiles** guardados como `.json` en `~/.config/waydroid-gaming/keymaps/`.
   - **Controles principales:**
     - **Aim (Cámara 360°):** Pulsa la tecla asignada (`Tab` o botón lateral del ratón como `MouseForward`) para bloquear/desbloquear el puntero. Pulsa `Esc` para liberar rápidamente.
     - **Disparo / Mira:** Asigna `MouseLeft` (Disparo) y `MouseRight` (Apuntar); ambos funcionan simultáneamente con el Aim sin suspender la cámara.
     - **WASD y teclas táctiles:** Arrastra los chips sobre el juego, ajusta el tamaño del joystick `WASD` y la caja segura del `Aim`.
     - **Contador de FPS (Benchmark):** Activa o desactiva la pastilla binaria **Mostrar contador de FPS** dentro del editor `KM` para mostrar únicamente el número de FPS reales en la esquina superior izquierda del emulador.

   <p align="center">
     <img src="https://benjaminduarte.lat/static/uploads/galeria/waydroid-gaming-1.webp?v=1798590454" alt="Free Fire con Keymapper activo en Waydroid Gaming" width="680" loading="lazy">
   </p>

4. **Recomendación para Shooters (Competitivo):**
   - **No uses una sensibilidad alta** en el Aim del keymapper (mantén la sensibilidad X/Y moderada o baja, por ejemplo entre `10%` y `25%`). Una sensibilidad excesivamente alta provoca que el toque virtual golpee muy rápido los bordes de la caja segura o sature el límite angular por frame del juego, empeorando la precisión y la suavidad del tracking.

---

### 2. Requisitos de Hardware y CPU (ARM vs x86)

- **Apps 100% ARM (muy exigentes en CPU):**
  - Los juegos compilados únicamente para ARM (por ejemplo *Free Fire*) dependen de traducción binaria (`libhoudini` / `libndk`), lo que genera una carga muy alta de CPU.
  - **Referencia real:** en un procesador de bajo consumo de **4 núcleos y 8 hilos** con gráficos integrados Vega 8 (por ejemplo **Ryzen 5 3550H**), correr *Free Fire* cuesta bastante debido al cuello de botella de la CPU.
  - **CPU recomendada para ARM:** mínimo **6 núcleos y 12 hilos** (idealmente con buen rendimiento mononúcleo y límite térmico estable). El rendimiento exacto varía según cómo tengas configurada tu CPU (perfil energético, límites TDP y núcleos asignados).
  - **GPU:** no necesita ser potente; una GPU integrada básica (Intel/AMD con soporte OpenGL/Mesa) es suficiente.
- **Apps nativas x86 / x86_64:**
  - Estas recomendaciones de CPU aplican **solo para apps 100% ARM**. Las aplicaciones con código **x86 / x86_64 nativo** corren fluidas incluso en **PCs de gama baja**.
- **Recomendación de tienda (Aurora Store):**
  - Instala **Aurora Store** dentro de Android y activa el **spoof de PC / Google Play Games x86** para obtener mayor compatibilidad y descargar variantes `x86` nativas siempre que existan.
- **Requisitos del sistema GNU/Linux (64 bits) y permisos (`sudo` único):**
  - **Sistema operativo y kernel:** distribución GNU/Linux de 64 bits (`x86_64` / `amd64`) con soporte del kernel para `binder` (`binder_linux` / `binderfs`), `lxc`, `polkit` y aceleración OpenGL/Mesa (si GBM no está disponible, utiliza renderizado por software `swiftshader` con mayor consumo de CPU).
  - **Base Wayland y compatibilidad del entorno gráfico:** el proyecto base de **Waydroid funciona sobre Wayland** (aquí **Waydroid Gaming** levanta un compositor **Weston** anidado con puente X11/GLX vía XWayland). Por ello, en **otro entorno gráfico distinto** (como sesiones X11 sin soporte adecuado, entornos Wayland puros sin XWayland o compositores con restricciones específicas), **puede que no funcione directamente** o requiera configuración adicional del entorno.
  - **Paquete `.deb` (Ubuntu/Debian):** al instalar con `apt`, resuelve e instala PySide6/Qt6, Weston, OpenGL, X11, `lzip` y `polkit`, e instala `/etc/polkit-1/rules.d/50-waydroid-gaming.rules` y `/etc/sudoers.d/waydroid-gaming`. Solo debería pedir `sudo` una vez al instalar (para usuarios del grupo `sudo`).
  - **Paquete `.rpm` (Fedora):** al instalar con `dnf`, instala `python3-pyside6`, `weston`, `waydroid`, `android-tools`, `lzip`, `polkit`, `mesa-libGL`, librerías X11, `/etc/polkit-1/rules.d/50-waydroid-gaming.rules` y `/etc/sudoers.d/waydroid-gaming`. Solo debería pedir `sudo` una vez al instalar (para usuarios del grupo `wheel`).
  - **`AppImage` (Linux universal — ideal para CachyOS, Bazzite, Fedora y Ubuntu/Debian):** incluye `python3`, `venv`, `pip`, PySide6/Qt6, Weston, `lzip`, `adb` y `scrcpy-server` empaquetados, pero sigue requiriendo soporte `binder` en el kernel del host, `lxc` y `waydroid-container`. En **CachyOS**, el kernel `linux-cachyos` ya trae `binder` integrado; en **Bazzite** (Fedora Atomic inmutable), se ejecuta directamente sin usar `dnf` tras habilitar Waydroid (`ujust setup-waydroid`). Intenta configurar permisos permanentes con una única solicitud `pkexec`/`sudo` en el primer arranque.
- **Cómo usar con una GPU NVIDIA:**
  - Waydroid usa **Mesa / GBM** dentro del contenedor Android, por lo que el **driver propietario de NVIDIA no soporta aceleración 3D directa** en Android (`waydroid_gaming/backend/graphics_manager.py` detecta `0x10de` y recomienda `swiftshader` cuando no hay alternativa Mesa).
  - **Opción 1 — Equipo híbrido (Intel/AMD iGPU + NVIDIA dGPU, recomendado):**
    - Ejecuta `waydroid-gaming` usando la **GPU integrada Intel o AMD** (no lances la app con `prime-run`, `__NV_PRIME_RENDER_OFFLOAD=1` ni `__GLX_VENDOR_LIBRARY_NAME=nvidia`).
    - Asegúrate de que `/var/lib/waydroid/waydroid.cfg` tenga en `[properties]`:
      ```ini
      ro.hardware.gralloc = gbm
      ro.hardware.egl = mesa
      ```
    - Si editaste el archivo, aplica los cambios con: `waydroid session stop && sudo systemctl restart waydroid-container`.
  - **Opción 2 — Solo GPU NVIDIA (driver propietario sin iGPU Intel/AMD):**
    - Usa **SwiftShader** (renderizado por software en CPU) añadiendo o ajustando en `/var/lib/waydroid/waydroid.cfg` bajo `[properties]`:
      ```ini
      ro.hardware.gralloc = default
      ro.hardware.egl = swiftshader
      ```
    - Reinicia la sesión y el contenedor: `waydroid session stop && sudo systemctl restart waydroid-container`.
    - *(Nota sobre `nouveau`)*: si usas el driver libre `nouveau` en lugar del driver propietario en GPUs compatibles, Waydroid puede usar `gbm`/`mesa`, aunque con menor rendimiento 3D que Intel/AMD.

#### Permisos sin `sudo` repetido (solución automática y manual por distribución)

Si al abrir o cerrar Waydroid Gaming ves ventanas de autenticación como estas:

| `/usr/bin/waydroid shell` | `/usr/bin/waydroid container start` | `/usr/bin/waydroid container stop` |
| :---: | :---: | :---: |
| <img src="https://benjaminduarte.lat/static/uploads/galeria/waydroid-gaming-4.webp?v=1798591147" alt="Aviso de permisos waydroid shell" width="300" loading="lazy"> | <img src="https://benjaminduarte.lat/static/uploads/galeria/waydroid-gaming-5.webp?v=1798591158" alt="Aviso de permisos waydroid container start" width="300" loading="lazy"> | <img src="https://benjaminduarte.lat/static/uploads/galeria/waydroid-gaming-6.webp?v=1798591170" alt="Aviso de permisos waydroid container stop" width="300" loading="lazy"> |

Esos tres avisos corresponden a los comandos privilegiados necesarios para iniciar, configurar y detener el contenedor Android:
- `/usr/bin/waydroid shell -- sh -c "setprop persist.waydroid.cursor_on_subsurface false"`
- `/usr/bin/waydroid container start`
- `/usr/bin/waydroid container stop`

Al instalar el paquete `.deb` o `.rpm`, tras inicializar/guardar el contenedor o al abrir la aplicación por primera vez, **Waydroid Gaming** intenta instalar automáticamente `/etc/polkit-1/rules.d/50-waydroid-gaming.rules` y `/etc/sudoers.d/waydroid-gaming` para conceder acceso permanente al usuario activo. **Nota:** este flujo automático de permisos **no fue testeado a fondo en todas las distribuciones y escenarios**; por lo general debería aplicarse pidiendo la contraseña `sudo` una sola vez y dejar de preguntar después, pero si te sigue pidiendo permisos (o si prefieres conservar un contenedor Waydroid antiguo en `/var/lib/waydroid`), sigue los pasos manuales de abajo.

Si en tu distribución no se aplicó correctamente (o prefieres configurarlo manualmente), ejecuta los comandos según tu sistema:

1. **Asegurar grupo administrador de tu usuario según tu distribución:**
   - **Ubuntu / Debian / Linux Mint / Pop!_OS:**
     ```bash
     sudo usermod -aG sudo "$USER"
     ```
   - **Fedora / RHEL / Nobara / Arch Linux / Manjaro (o distros con grupo `wheel`):**
     ```bash
     sudo usermod -aG wheel "$USER"
     ```
     *(En Arch Linux asegúrate además de tener descomentada la línea `%wheel ALL=(ALL:ALL) ALL` en `sudo visudo`).*

2. **Solución manual universal (dar acceso permanente al usuario activo vía `sudoers` + `polkit`):**
   ```bash
   WAYDROID_BIN="$(command -v waydroid || echo /usr/bin/waydroid)"
   SYSTEMCTL_BIN="$(command -v systemctl || echo /usr/bin/systemctl)"
   cat <<EOF | sudo tee /etc/sudoers.d/waydroid-gaming >/dev/null
   $USER ALL=(root) NOPASSWD: $WAYDROID_BIN container start, $WAYDROID_BIN container stop, $WAYDROID_BIN container restart, $WAYDROID_BIN shell *, $WAYDROID_BIN prop *, $WAYDROID_BIN upgrade *, $SYSTEMCTL_BIN start waydroid-container, $SYSTEMCTL_BIN stop waydroid-container, $SYSTEMCTL_BIN restart waydroid-container
   EOF
   sudo chmod 0440 /etc/sudoers.d/waydroid-gaming
   sudo visudo -cf /etc/sudoers.d/waydroid-gaming
   ```
   Y si también deseas copiar la regla `polkit` manualmente:
   ```bash
   # Si instalaste .deb o .rpm:
   sudo install -Dm644 /usr/share/waydroid-gaming/50-waydroid-gaming.rules /etc/polkit-1/rules.d/50-waydroid-gaming.rules
   # O desde el repositorio fuente:
   # sudo install -Dm644 packaging/common/50-waydroid-gaming.rules /etc/polkit-1/rules.d/50-waydroid-gaming.rules
   ```

---

### 3. Arquitectura Técnica (Ventanas y Keymapper)

#### Cómo se programaron las ventanas
- **Framework UI:** Python 3.10+ con **PySide6 (Qt 6)**.
  - **Pantalla de instalación inicial (`SetupShell.qml`):** interfaz declarativa en **QML** cargada mediante `QQuickView` (`QWidget.createWindowContainer`) para instalar Waydroid y elegir la capa ARM.
  - **Ventana principal del emulador (`EmulatorWindow` en `waydroid_gaming/app.py`):** construida en **QtWidgets** sin bordes innecesarios, con barra lateral derecha (`KM`, `APK`, `RES`, `ARM`, `FS`, idioma) y diálogos independientes.
- **Renderizado sin copias (Zero-Copy GPU) del contenedor:**
  - `GamingWindowController` (`waydroid_gaming/window/gaming_window.py`) inicia un compositor **Weston** anidado (`--backend=x11-backend.so --shell=kiosk-shell.so`) donde Waydroid dibuja la sesión Android.
  - `app.py` redirige la ventana de Weston offscreen mediante `XCompositeRedirectWindow(..., CompositeRedirectManual)` y hace su área de entrada transparente (`XFixesSetWindowShapeRegion`).
  - `_ViewportGLWindow` (`QOpenGLWindow`) vincula el pixmap de Weston directamente como textura OpenGL en GPU mediante **`GLX_EXT_texture_from_pixmap`** (`glXBindTexImageEXT`) con filtrado bilineal `GL_LINEAR` y notificación de cambios por **`XDamage`**, evitando lecturas GPU→CPU (`XShmGetImage` queda solo como respaldo automático si GLX no está disponible).

#### Componentes del Keymapper
- **Contrato (`waydroid_gaming/keymapper/engine_contract.py`):** define la interfaz abstracta `KeymapperEngineContract` (`start`, `stop`, `set_profile`, `set_screen_size`, `handle_key_press`, `handle_key_release`, `handle_mouse_delta`).
- **Motor de inyección (`waydroid_gaming/keymapper/scrcpy_engine.py`):**
  - Empuja e inicia `scrcpy-server` v3.3.4 por ADB (`video=false audio=false control=true`) y envía paquetes binarios `INJECT_TOUCH_EVENT` (32 bytes big-endian) por socket TCP local.
  - Aísla canales táctiles por `pointer_id` independientes: cámara alternante (`POINTER_AIM_A = 9001`, `POINTER_AIM_B = 9002`), joystick `WASD` (`POINTER_WASD = 9003`) y botones de acción (`POINTER_TAP_BASE + idx`).
  - Implementa **sub-stepping** (`max_step = 0.028`) y **Touch Reset asíncrono** (`10 ms` entre `ACTION_UP` y el nuevo `ACTION_DOWN`, más `2 ms` antes del `ACTION_MOVE` drenado por `flush_pending_aim()`).
- **Captura de ratón (`waydroid_gaming/app.py`):** usa `QWindow.setMouseGrabEnabled()` con deltas incrementales desde `_aim_last_pos`, recienteo por caja interna (`48..120 px`) para evitar aceleraciones exponenciales por warp en XWayland, y desactivación del Aim únicamente ante pérdida real de ventana/aplicación.
- **Contador FPS Benchmark (`FpsBenchmarkCounter` en `waydroid_gaming/window/gaming_window.py` + `_ViewportGLWindow` en `app.py`):** mide los frames reales reportados por `XDamage` / renderizado en una ventana deslizante de 1 segundo y dibuja solo el número de FPS en pantalla cuando se activa desde su botón tipo pastilla en `KM`.
- **Modelos y perfiles (`waydroid_gaming/keymapper/models.py`):** `KeyBinding`, `KeymapProfile` y `KeymapStore` para gestionar múltiples perfiles `.json` persistentes.
- **Mitigación Android 13 y limpieza de menú (`bridge.py` / `waydroid_service.py`):** anula `back_gesture_inset_scale_left/right = 0` al conectar ADB y vigila `~/.local/share/applications` con `QFileSystemWatcher` para eliminar al instante accesos directos generados por Waydroid.

---

### 4. Guía de Instalación Rápida (`AppImage`) y Compilación

> El repositorio incluye el código fuente junto con los traductores ARM locales (`waydroid_gaming/assets/translators/*.zip`) y `adb` (`waydroid_gaming/assets/bin/adb`) para facilitar la compilación directa. Los instaladores compilados (`.deb`, `.rpm`, `.AppImage`) se excluyen mediante `.gitignore` para distribuirse en **Releases**.

#### Opción rápida: ejecutar con `AppImage` (sin compilar)

Descarga `Waydroid_Gaming-x86_64.AppImage` desde **Releases** y asegúrate de tener las utilidades base del contenedor en tu distro:

- **CachyOS (Arch gaming — `linux-cachyos` ya incluye `binder` en el kernel):**
  ```bash
  sudo pacman -S --needed waydroid lxc lzip polkit dnsmasq iptables-nft mesa xorg-xwayland
  chmod +x Waydroid_Gaming-x86_64.AppImage
  ./Waydroid_Gaming-x86_64.AppImage
  ```

- **Bazzite (Fedora Atomic / inmutable — recomendado usar `AppImage` en lugar de `.rpm`):**
  ```bash
  # Si aún no inicializaste Waydroid en Bazzite, habilítalo primero con ujust:
  ujust setup-waydroid
  chmod +x Waydroid_Gaming-x86_64.AppImage
  ./Waydroid_Gaming-x86_64.AppImage
  ```

- **Fedora / Ultramarine / Nobara (alternativa portable al `.rpm`):**
  ```bash
  sudo dnf install -y waydroid lxc polkit dnsmasq iptables-nft xorg-x11-server-Xwayland mesa-dri-drivers
  chmod +x Waydroid_Gaming-x86_64.AppImage
  ./Waydroid_Gaming-x86_64.AppImage
  ```

- **Ubuntu / Debian / Linux Mint / Kubuntu (alternativa portable al `.deb`):**
  ```bash
  sudo apt update && sudo apt install -y lxc polkitd iptables dnsmasq-base xwayland libgl1-mesa-dri
  # Nota: si aún no tienes waydroid instalado, el propio AppImage incluye paquetes offline de Waydroid para Ubuntu/Debian.
  chmod +x Waydroid_Gaming-x86_64.AppImage
  ./Waydroid_Gaming-x86_64.AppImage
  ```

#### Compilación paso a paso desde código fuente

##### Paso 1: Clonar el repositorio e instalar dependencias

**En Ubuntu / Debian / Linux Mint / Kubuntu (64-bit):**
```bash
git clone <URL_DEL_REPOSITORIO> waydroid-gaming
cd waydroid-gaming
sudo apt update
sudo apt install -y \
  python3 python3-venv python3-pip \
  python3-pyside6.qtcore python3-pyside6.qtgui python3-pyside6.qtwidgets \
  python3-pyside6.qtopengl python3-pyside6.qtqml python3-pyside6.qtquick \
  python3-pyside6.qtquickcontrols2 python3-pyside6.qtnetwork \
  qml6-module-qtquick-controls qml6-module-qtquick-dialogs \
  qml6-module-qtquick-layouts qml6-module-qtquick-window \
  qml6-module-qtquick-templates qml6-module-qtquick-shapes \
  libgl1 libglx0 libegl1 libgles2 libgl1-mesa-dri \
  libx11-6 libxdamage1 libxcomposite1 libxfixes3 libxext6 \
  libxcb-cursor0 libxcb-icccm4 libxcb-image0 libxcb-keysyms1 \
  libxcb-render-util0 libxcb-xinput0 libxkbcommon-x11-0 \
  weston adb lzip pciutils curl ca-certificates libglib2.0-bin dbus lxc iptables dnsmasq-base dpkg-dev
```

**En Fedora / Ultramarine / Nobara (64-bit):**
```bash
git clone <URL_DEL_REPOSITORIO> waydroid-gaming
cd waydroid-gaming
sudo dnf install -y \
  python3 python3-pip python3-pyside6 qt6-qtdeclarative weston \
  android-tools lzip polkit pciutils curl ca-certificates glib2 dbus-daemon \
  lxc iptables-nft dnsmasq xorg-x11-server-Xwayland \
  libX11 libXext libXdamage libXcomposite libXfixes \
  xcb-util-cursor xcb-util-wm xcb-util-image xcb-util-keysyms xcb-util-renderutil libxkbcommon-x11 \
  mesa-libGL mesa-dri-drivers mesa-libEGL libglvnd-glx libglvnd-egl libglvnd-gles rpm-build
```

**En Arch Linux / Manjaro / CachyOS (base para `AppImage` o fuente):**
```bash
sudo pacman -S --needed \
  python python-pip pyside6 qt6-declarative weston waydroid lxc lzip \
  polkit pciutils curl ca-certificates dnsmasq iptables-nft mesa xorg-xwayland \
  xcb-util-cursor xcb-util-wm xcb-util-image xcb-util-keysyms xcb-util-renderutil libxkbcommon-x11
# Nota: los kernels linux-cachyos y linux-zen ya traen binder incluido; en kernel linux estándar instala binder_linux-dkms desde AUR.
```

##### Paso 2: Verificar pruebas y ejecutar desde código fuente
```bash
python3 -m unittest discover -s tests -v
./bin/waydroid-gaming
```

##### Paso 3: Compilar instaladores de 64 bits (`.deb`, `.rpm` y `.AppImage`)

1. **Ubuntu / Debian (`.deb` 64-bit):**
   ```bash
   bash packaging/debian/build_deb.sh
   # Salida: packaging/out/waydroid-gaming_1.0_amd64.deb
   # Instalar localmente:
   sudo apt install -y ./packaging/out/waydroid-gaming_1.0_amd64.deb
   ```

2. **Fedora (`.rpm` 64-bit):**
   ```bash
   bash packaging/fedora/build_rpm.sh
   # Salida: packaging/out/waydroid-gaming-1.0-1.*.x86_64.rpm
   # Instalar localmente:
   sudo dnf install -y ./packaging/out/waydroid-gaming-1.0-1*.x86_64.rpm
   ```

3. **AppImage Universal Linux (`x86_64`):**
   ```bash
   # Descarga appimagetool-x86_64.AppImage en tu PATH si aún no lo tienes:
   wget -O appimagetool https://github.com/AppImage/appimagetool/releases/download/continuous/appimagetool-x86_64.AppImage
   chmod +x appimagetool && sudo mv appimagetool /usr/local/bin/

   bash packaging/appimage/build_appimage.sh
   # Salida: packaging/out/Waydroid_Gaming-x86_64.AppImage
   chmod +x packaging/out/Waydroid_Gaming-x86_64.AppImage
   ./packaging/out/Waydroid_Gaming-x86_64.AppImage
   ```

> *(Opcional)* Los traductores ARM (`waydroid_gaming/assets/translators/*.zip`) y `adb` (`waydroid_gaming/assets/bin/adb`) ya vienen incluidos en el repositorio. Si además deseas generar el bundle **100% offline** con dependencias Qt6/Waydroid `.deb`, coloca esos `.deb` en `packaging/offline_debs/` y `waydroid_gaming/assets/waydroid_debs/` antes de ejecutar `bash packaging/build_all.sh`.

---

### 5. Cómo desinstalar / borrar Waydroid Gaming

1. **Si instalaste con `.deb` (Ubuntu / Debian / Linux Mint / Kubuntu):**
   ```bash
   sudo apt purge -y waydroid-gaming
   sudo apt autoremove -y
   ```

2. **Si instalaste con `.rpm` (Fedora / Ultramarine / Nobara):**
   ```bash
   sudo dnf remove -y waydroid-gaming
   ```

3. **Si usaste el `AppImage` universal:**
   ```bash
   rm -f Waydroid_Gaming-x86_64.AppImage
   ```

4. **Borrar configuración local, perfiles del keymapper (`.json`), caché y reglas `polkit` / `sudoers` (opcional):**
   ```bash
   rm -rf ~/.config/waydroid-gaming ~/.local/share/waydroid-gaming ~/.cache/waydroid-gaming
   sudo rm -f /etc/polkit-1/rules.d/50-waydroid-gaming.rules /etc/sudoers.d/waydroid-gaming
   ```

5. **Borrar también el contenedor Waydroid y datos de Android (opcional, borra tus juegos y apps Android):**

   - **Ubuntu / Debian / Linux Mint / Kubuntu:**
     ```bash
     waydroid session stop || true
     sudo waydroid container stop || true
     sudo rm -rf /var/lib/waydroid ~/.local/share/waydroid ~/.local/share/applications/waydroid.*.desktop
     sudo apt purge -y waydroid
     sudo apt autoremove -y
     ```

   - **Fedora / Ultramarine / Nobara:**
     ```bash
     waydroid session stop || true
     sudo waydroid container stop || true
     sudo rm -rf /var/lib/waydroid ~/.local/share/waydroid ~/.local/share/applications/waydroid.*.desktop
     sudo dnf remove -y waydroid
     ```

   - **AppImage universal / otras distros (Arch, Manjaro, etc.):**
     ```bash
     waydroid session stop || true
     sudo waydroid container stop || true
     sudo rm -rf /var/lib/waydroid ~/.local/share/waydroid ~/.local/share/applications/waydroid.*.desktop
     ```
     Luego desinstala el paquete `waydroid` usando el gestor de paquetes de tu distribución (puede variar según el sistema, por ejemplo `sudo pacman -Rns waydroid` en Arch).

[⬆️ Volver arriba](#waydroid-gaming)

</details>

<details>
<summary id="english"><strong>🇺🇸 English</strong></summary>

### 1. Quick User Guide

1. **First-Run Setup & Android Launcher:**
   - Launch **Waydroid Gaming** (`waydroid-gaming`). If no Waydroid container is installed yet, the initial installer window opens first to configure the Android container (VANILLA or GAPPS) and install your chosen local ARM translator (`libhoudini` recommended for games like *Free Fire*, `libndk`, or native `x86`):

   <p align="center">
     <img src="https://benjaminduarte.lat/static/uploads/galeria/waydroid-gaming-7.webp?v=1798593994" alt="Initial Waydroid Gaming installer window when no container is installed" width="560" loading="lazy">
   </p>

   - Stock Waydroid `.desktop` entries are automatically hidden, and any app `.desktop` files created by Android in `~/.local/share/applications` during installation or in-app downloads are continuously removed so only **Waydroid Gaming** stays in your application menu. Once booted, you get the windowed Android/LineageOS viewport with the right-side tool rail:
   - **Android system language:** the sidebar language button only changes the **Waydroid Gaming** launcher UI; Android's system language is changed directly from inside **Android** (*Settings* → *System* → *Languages & input* → *Languages*).

   <p align="center">
     <img src="https://benjaminduarte.lat/static/uploads/galeria/waydroid-gaming-3.webp?v=1798590622" alt="Waydroid Gaming Android/LineageOS menu" width="680" loading="lazy">
   </p>

2. **Resolutions (`16:9`, `21:9`, and `4:3`):**
   - Click **`RES`** on the right rail to switch between **16:9**, **21:9**, and **4:3** (`540p` to `2160p`, fixed `60 FPS` cap).
   - Monitor size detection reads the real active display mode (`Mutter DisplayConfig` / `/sys/class/drm`) so fractional desktop scaling does not under-report your panel resolution.

   <p align="center">
     <img src="https://benjaminduarte.lat/static/uploads/galeria/waydroid-gaming-2.webp?v=1798590466" alt="Free Fire menu in Waydroid Gaming" width="680" loading="lazy">
   </p>

3. **Keymapper & `.json` Profiles:**
   - Click **`KM`** on the right rail to open the editor.
   - You can create, rename, switch, and delete **1 or more profiles** stored as `.json` files in `~/.config/waydroid-gaming/keymaps/`.
   - **Core controls:**
     - **Aim (360° camera):** Press your bound Aim key (`Tab` or side mouse button such as `MouseForward`) to lock/unlock the cursor. Press `Esc` to unlock anytime.
     - **Fire / Scope:** Bind `MouseLeft` (Fire) and `MouseRight` (Scope); both work concurrently while Aim is locked without interrupting camera movement.
     - **WASD & Tap keys:** Drag control chips anywhere over the viewport and resize `WASD` or the `Aim` safe swipe box.
     - **Benchmark FPS Counter:** Toggle the **Show FPS Counter** binary pill inside `KM` to display only the real-time numeric FPS readout in the top-left corner of the emulator viewport.

   <p align="center">
     <img src="https://benjaminduarte.lat/static/uploads/galeria/waydroid-gaming-1.webp?v=1798590454" alt="Free Fire with active keymapper in Waydroid Gaming" width="680" loading="lazy">
   </p>

4. **Recommendation for Shooters (Competitive Play):**
   - **Do not use high sensitivity** in the keymapper Aim settings (keep Aim X/Y sensitivity moderate or low, e.g. `10%–25%`). Very high sensitivity pushes the virtual finger across the swipe box too aggressively and can saturate in-game turn-rate limits, hurting aim precision and smoothness.

---

### 2. Hardware & CPU Requirements (ARM vs Native x86)

- **100% ARM Apps (CPU-Intensive):**
  - Games compiled solely for ARM (such as *Free Fire*) rely on binary translation (`libhoudini` / `libndk`), which places heavy demand on the host CPU.
  - **Real-world benchmark reference:** a **4-core / 8-thread low-power Ryzen 5 3550H with Vega 8** struggles noticeably to run *Free Fire* smoothly due to the CPU bottleneck.
  - **Recommended CPU for ARM games:** at least **6 cores / 12 threads** (performance also varies depending on your CPU power profile, TDP limits, and core allocation).
  - **GPU:** requirements are modest—even an entry-level integrated GPU with OpenGL/Mesa support is sufficient.
- **Native x86 / x86_64 Apps:**
  - These demanding CPU requirements apply **only to 100% ARM apps**. Applications that ship **native x86 / x86_64** binaries run smoothly even on **low-end PCs**.
- **Store Recommendation (Aurora Store):**
  - Install **Aurora Store** inside Android and enable the **x86 PC / Google Play Games spoof** for broader compatibility and native x86 builds whenever available.
- **64-bit GNU/Linux System Requirements & Single-`sudo` Permissions:**
  - **OS & Kernel:** 64-bit (`x86_64` / `amd64`) GNU/Linux distribution with kernel `binder` support (`binder_linux` / `binderfs`), `lxc`, `polkit`, and OpenGL/Mesa acceleration (falls back to `swiftshader` software rendering at higher CPU cost if GBM is unsupported).
  - **Wayland Base & Display Server Compatibility:** upstream **Waydroid is Wayland-based** (**Waydroid Gaming** runs a nested **Weston** Wayland compositor bridged to an X11/XWayland GLX viewport). On **other display environments** (e.g., certain X11 setups, pure Wayland sessions with XWayland disabled, or restricted compositors), **it may not work out of the box** without extra environment adjustments.
  - **`.deb` Package (Ubuntu/Debian):** `apt` installs PySide6/Qt6, Weston, OpenGL, X11, `lzip`, and `polkit`, plus `/etc/polkit-1/rules.d/50-waydroid-gaming.rules` and `/etc/sudoers.d/waydroid-gaming`. Should only require `sudo` once during installation (for users in the `sudo` group).
  - **`.rpm` Package (Fedora):** `dnf` installs `python3-pyside6`, `weston`, `waydroid`, `android-tools`, `lzip`, `polkit`, `mesa-libGL`, X11 libraries, `/etc/polkit-1/rules.d/50-waydroid-gaming.rules`, and `/etc/sudoers.d/waydroid-gaming`. Should only require `sudo` once during installation (for users in the `wheel` group).
  - **`AppImage` (Universal Linux — ideal for CachyOS, Bazzite, Fedora & Ubuntu/Debian):** bundles `python3`, `venv`, `pip`, Qt6/PySide6, Weston, `lzip`, `adb`, and `scrcpy-server`, while still requiring host `binder` kernel support, `lxc`, and `waydroid-container`. On **CachyOS**, `linux-cachyos` already ships `binder` built-in; on **Bazzite** (immutable Fedora Atomic), run the `AppImage` directly without `dnf` after enabling Waydroid (`ujust setup-waydroid`). Attempts a single `pkexec`/`sudo` prompt on first launch to configure permanent rules.
- **How to Use with an NVIDIA GPU:**
  - Waydroid relies on **Mesa / GBM** inside the Android container, so the **proprietary NVIDIA driver does not support direct 3D hardware acceleration** inside Android (`waydroid_gaming/backend/graphics_manager.py` detects `0x10de` and recommends `swiftshader`).
  - **Option 1 — Hybrid System (Intel/AMD iGPU + NVIDIA dGPU, recommended):**
    - Run `waydroid-gaming` on your **Intel or AMD integrated GPU** (do not launch it with `prime-run`, `__NV_PRIME_RENDER_OFFLOAD=1`, or `__GLX_VENDOR_LIBRARY_NAME=nvidia`).
    - Ensure `/var/lib/waydroid/waydroid.cfg` under `[properties]` has:
      ```ini
      ro.hardware.gralloc = gbm
      ro.hardware.egl = mesa
      ```
    - After editing, apply changes with: `waydroid session stop && sudo systemctl restart waydroid-container`.
  - **Option 2 — NVIDIA-Only Desktop (proprietary driver, no Intel/AMD iGPU):**
    - Use **SwiftShader** (CPU software rendering) by setting in `/var/lib/waydroid/waydroid.cfg` under `[properties]`:
      ```ini
      ro.hardware.gralloc = default
      ro.hardware.egl = swiftshader
      ```
    - Restart the session and container: `waydroid session stop && sudo systemctl restart waydroid-container`.
    - **Performance note:** `swiftshader` runs Android rendering on the CPU, so 3D games will perform noticeably worse than on Intel/AMD GPUs and rely even more on a strong 6+ core / 12+ thread CPU. *(As an experimental alternative on supported older GPUs, the open-source `nouveau` Mesa driver works with `gbm`/`mesa`, though 3D performance is limited).*

#### Passwordless Permissions (Automatic & Manual Per-Distro Fix)

If you see authentication prompts like these when opening or closing Waydroid Gaming:

| `/usr/bin/waydroid shell` | `/usr/bin/waydroid container start` | `/usr/bin/waydroid container stop` |
| :---: | :---: | :---: |
| <img src="https://benjaminduarte.lat/static/uploads/galeria/waydroid-gaming-4.webp?v=1798591147" alt="Waydroid shell permission prompt" width="300" loading="lazy"> | <img src="https://benjaminduarte.lat/static/uploads/galeria/waydroid-gaming-5.webp?v=1798591158" alt="Waydroid container start permission prompt" width="300" loading="lazy"> | <img src="https://benjaminduarte.lat/static/uploads/galeria/waydroid-gaming-6.webp?v=1798591170" alt="Waydroid container stop permission prompt" width="300" loading="lazy"> |

Those three prompts correspond to the privileged commands used to start, configure, and stop the Android container:
- `/usr/bin/waydroid shell -- sh -c "setprop persist.waydroid.cursor_on_subsurface false"`
- `/usr/bin/waydroid container start`
- `/usr/bin/waydroid container stop`

When installing the `.deb` or `.rpm` package, after initializing/saving the container, or on the first launch, **Waydroid Gaming** attempts to automatically install `/etc/polkit-1/rules.d/50-waydroid-gaming.rules` and `/etc/sudoers.d/waydroid-gaming` to grant permanent passwordless access to the active user. **Note:** this automatic permission setup **has not been thoroughly tested end-to-end across every distribution and setup**; generally it should apply after asking for your `sudo` password once and stop prompting afterwards, but if it still asks (or if you keep an existing/older Waydroid container in `/var/lib/waydroid`), follow the manual steps below.

If it did not apply automatically on your distribution (or you want to configure it manually), run the commands for your distro:

1. **Ensure your user belongs to your distro's admin group:**
   - **Ubuntu / Debian / Linux Mint / Pop!_OS:**
     ```bash
     sudo usermod -aG sudo "$USER"
     ```
   - **Fedora / RHEL / Nobara / Arch Linux / Manjaro (or `wheel`-based distros):**
     ```bash
     sudo usermod -aG wheel "$USER"
     ```
     *(On Arch Linux, make sure `%wheel ALL=(ALL:ALL) ALL` is uncommented via `sudo visudo`).*

2. **Universal manual fix (grant permanent passwordless `sudoers` access to the active user):**
   ```bash
   WAYDROID_BIN="$(command -v waydroid || echo /usr/bin/waydroid)"
   SYSTEMCTL_BIN="$(command -v systemctl || echo /usr/bin/systemctl)"
   cat <<EOF | sudo tee /etc/sudoers.d/waydroid-gaming >/dev/null
   $USER ALL=(root) NOPASSWD: $WAYDROID_BIN container start, $WAYDROID_BIN container stop, $WAYDROID_BIN container restart, $WAYDROID_BIN shell *, $WAYDROID_BIN prop *, $WAYDROID_BIN upgrade *, $SYSTEMCTL_BIN start waydroid-container, $SYSTEMCTL_BIN stop waydroid-container, $SYSTEMCTL_BIN restart waydroid-container
   EOF
   sudo chmod 0440 /etc/sudoers.d/waydroid-gaming
   sudo visudo -cf /etc/sudoers.d/waydroid-gaming
   ```
   And optionally install/refresh the `polkit` rule manually:
   ```bash
   # If installed via .deb or .rpm:
   sudo install -Dm644 /usr/share/waydroid-gaming/50-waydroid-gaming.rules /etc/polkit-1/rules.d/50-waydroid-gaming.rules
   # Or from the source repository:
   # sudo install -Dm644 packaging/common/50-waydroid-gaming.rules /etc/polkit-1/rules.d/50-waydroid-gaming.rules
   ```

---

### 3. Technical Architecture (Windows & Keymapper Components)

#### Windowing Architecture (How the Windows Were Built)
- **UI Stack:** Python 3.10+ with **PySide6 (Qt 6)**.
  - **Setup View (`SetupShell.qml`):** declarative **QML** interface hosted via `QQuickView` (`QWidget.createWindowContainer`) for Waydroid initialization and ARM translator setup.
  - **Gaming Viewport (`EmulatorWindow` in `waydroid_gaming/app.py`):** **QtWidgets** main window with a right-edge rail (`KM`, `APK`, `RES`, `ARM`, `FS`, language) and dedicated modal dialogs.
- **Zero-Copy GPU Rendering Pipeline:**
  - `GamingWindowController` (`waydroid_gaming/window/gaming_window.py`) launches a nested **Weston** compositor (`--backend=x11-backend.so --shell=kiosk-shell.so`) for the Android container.
  - `app.py` redirects Weston's X11 window offscreen with `XCompositeRedirectWindow(..., CompositeRedirectManual)` and clears its input shape (`XFixesSetWindowShapeRegion`).
  - `_ViewportGLWindow` (`QOpenGLWindow`) binds Weston's backing pixmap directly to an OpenGL texture on the GPU via **`GLX_EXT_texture_from_pixmap`** (`glXBindTexImageEXT`) with `GL_LINEAR` scaling and **`XDamage`** change notifications, avoiding GPU→CPU readbacks (`XShmGetImage` remains only as an automatic fallback).

#### Keymapper Components
- **Engine Contract (`waydroid_gaming/keymapper/engine_contract.py`):** abstract `KeymapperEngineContract` interface (`start`, `stop`, `set_profile`, `set_screen_size`, `handle_key_press`, `handle_key_release`, `handle_mouse_delta`).
- **Touch Injection Engine (`waydroid_gaming/keymapper/scrcpy_engine.py`):**
  - Runs `scrcpy-server` v3.3.4 over ADB (`video=false audio=false control=true`) and sends 32-byte big-endian `INJECT_TOUCH_EVENT` packets over a forwarded local TCP socket.
  - Isolates concurrent multi-touch slots via independent `pointer_id` channels (`POINTER_AIM_A = 9001`, `POINTER_AIM_B = 9002`, `POINTER_WASD = 9003`, `POINTER_TAP_BASE + idx`).
  - Implements **sub-stepping** (`max_step = 0.028`) and **non-blocking Touch Reset** (`10 ms` `ACTION_UP`→`ACTION_DOWN` gap + `2 ms` `ACTION_DOWN`→`ACTION_MOVE` gap drained by `flush_pending_aim()`).
- **Mouse Lock & Delta Tracking (`waydroid_gaming/app.py`):** uses Qt's native `QWindow.setMouseGrabEnabled()` with incremental position tracking (`_aim_last_pos`), inner-box recentering (`48..120 px`) to avoid XWayland warp double-counting, and window-level activation checks so mouse clicks never drop Aim.
- **Benchmark FPS Counter (`FpsBenchmarkCounter` in `waydroid_gaming/window/gaming_window.py` + `_ViewportGLWindow` in `app.py`):** tracks real presented/`XDamage` viewport frames over a 1-second sliding window and renders only the numeric FPS counter on screen when enabled via the binary pill switch in `KM`.
- **Profiles & Storage (`waydroid_gaming/keymapper/models.py`):** `KeyBinding`, `KeymapProfile`, and `KeymapStore` managing 1 or more persistent `.json` profiles.
- **Android 13 Gesture Mitigation & Menu Guard (`bridge.py` / `waydroid_service.py`):** sets `back_gesture_inset_scale_left/right = 0` on ADB connect and watches `~/.local/share/applications` with `QFileSystemWatcher` to remove auto-generated Waydroid app `.desktop` entries immediately.

---

### 4. Quick Install (`AppImage`) & Build Guide

> The repository includes the source code together with the local ARM translators (`waydroid_gaming/assets/translators/*.zip`) and `adb` (`waydroid_gaming/assets/bin/adb`) so users can build directly. Compiled installers (`.deb`, `.rpm`, `.AppImage`) are excluded via `.gitignore` for **GitHub Releases**.

#### Quick Option: Run directly with `AppImage` (No compiling required)

Download `Waydroid_Gaming-x86_64.AppImage` from **GitHub Releases** and ensure the host Waydroid/container base is ready on your distro:

- **CachyOS (Arch gaming — `linux-cachyos` kernel already includes `binder`):**
  ```bash
  sudo pacman -S --needed waydroid lxc lzip polkit dnsmasq iptables-nft mesa xorg-xwayland
  chmod +x Waydroid_Gaming-x86_64.AppImage
  ./Waydroid_Gaming-x86_64.AppImage
  ```

- **Bazzite (Immutable Fedora Atomic — use `AppImage` instead of `.rpm`):**
  ```bash
  # If Waydroid is not enabled yet on Bazzite, initialize it first via ujust:
  ujust setup-waydroid
  chmod +x Waydroid_Gaming-x86_64.AppImage
  ./Waydroid_Gaming-x86_64.AppImage
  ```

- **Fedora / Ultramarine / Nobara (portable alternative to `.rpm`):**
  ```bash
  sudo dnf install -y waydroid lxc polkit dnsmasq iptables-nft xorg-x11-server-Xwayland mesa-dri-drivers
  chmod +x Waydroid_Gaming-x86_64.AppImage
  ./Waydroid_Gaming-x86_64.AppImage
  ```

- **Ubuntu / Debian / Linux Mint / Kubuntu (portable alternative to `.deb`):**
  ```bash
  sudo apt update && sudo apt install -y lxc polkitd iptables dnsmasq-base xwayland libgl1-mesa-dri
  # Note: if waydroid is not installed yet, the AppImage/setup bundles offline Waydroid .debs for Ubuntu/Debian.
  chmod +x Waydroid_Gaming-x86_64.AppImage
  ./Waydroid_Gaming-x86_64.AppImage
  ```

#### Building from source step by step

##### Step 1: Clone the repository and install dependencies

**Ubuntu / Debian / Linux Mint / Kubuntu (64-bit):**
```bash
git clone <REPOSITORY_URL> waydroid-gaming
cd waydroid-gaming
sudo apt update
sudo apt install -y \
  python3 python3-venv python3-pip \
  python3-pyside6.qtcore python3-pyside6.qtgui python3-pyside6.qtwidgets \
  python3-pyside6.qtopengl python3-pyside6.qtqml python3-pyside6.qtquick \
  python3-pyside6.qtquickcontrols2 python3-pyside6.qtnetwork \
  qml6-module-qtquick-controls qml6-module-qtquick-dialogs \
  qml6-module-qtquick-layouts qml6-module-qtquick-window \
  qml6-module-qtquick-templates qml6-module-qtquick-shapes \
  libgl1 libglx0 libegl1 libgles2 libgl1-mesa-dri \
  libx11-6 libxdamage1 libxcomposite1 libxfixes3 libxext6 \
  libxcb-cursor0 libxcb-icccm4 libxcb-image0 libxcb-keysyms1 \
  libxcb-render-util0 libxcb-xinput0 libxkbcommon-x11-0 \
  weston adb lzip pciutils curl ca-certificates libglib2.0-bin dbus lxc iptables dnsmasq-base dpkg-dev
```

**Fedora / Ultramarine / Nobara (64-bit):**
```bash
git clone <REPOSITORY_URL> waydroid-gaming
cd waydroid-gaming
sudo dnf install -y \
  python3 python3-pip python3-pyside6 qt6-qtdeclarative weston \
  android-tools lzip polkit pciutils curl ca-certificates glib2 dbus-daemon \
  lxc iptables-nft dnsmasq xorg-x11-server-Xwayland \
  libX11 libXext libXdamage libXcomposite libXfixes \
  xcb-util-cursor xcb-util-wm xcb-util-image xcb-util-keysyms xcb-util-renderutil libxkbcommon-x11 \
  mesa-libGL mesa-dri-drivers mesa-libEGL libglvnd-glx libglvnd-egl libglvnd-gles rpm-build
```

**Arch Linux / Manjaro / CachyOS (`AppImage` host deps or source):**
```bash
sudo pacman -S --needed \
  python python-pip pyside6 qt6-declarative weston waydroid lxc lzip \
  polkit pciutils curl ca-certificates dnsmasq iptables-nft mesa xorg-xwayland \
  xcb-util-cursor xcb-util-wm xcb-util-image xcb-util-keysyms xcb-util-renderutil libxkbcommon-x11
# Note: linux-cachyos and linux-zen already include binder built-in; on the standard linux kernel, install binder_linux-dkms from AUR.
```

##### Step 2: Run unit tests and launch from source
```bash
python3 -m unittest discover -s tests -v
./bin/waydroid-gaming
```

##### Step 3: Build 64-bit packages (`.deb`, `.rpm`, and `.AppImage`)

1. **Ubuntu / Debian (`.deb` 64-bit):**
   ```bash
   bash packaging/debian/build_deb.sh
   # Output: packaging/out/waydroid-gaming_1.0_amd64.deb
   # Local install:
   sudo apt install -y ./packaging/out/waydroid-gaming_1.0_amd64.deb
   ```

2. **Fedora (`.rpm` 64-bit):**
   ```bash
   bash packaging/fedora/build_rpm.sh
   # Output: packaging/out/waydroid-gaming-1.0-1.*.x86_64.rpm
   # Local install:
   sudo dnf install -y ./packaging/out/waydroid-gaming-1.0-1*.x86_64.rpm
   ```

3. **Universal Linux AppImage (`x86_64`):**
   ```bash
   # Download appimagetool-x86_64.AppImage into PATH if not installed:
   wget -O appimagetool https://github.com/AppImage/appimagetool/releases/download/continuous/appimagetool-x86_64.AppImage
   chmod +x appimagetool && sudo mv appimagetool /usr/local/bin/

   bash packaging/appimage/build_appimage.sh
   # Output: packaging/out/Waydroid_Gaming-x86_64.AppImage
   chmod +x packaging/out/Waydroid_Gaming-x86_64.AppImage
   ./packaging/out/Waydroid_Gaming-x86_64.AppImage
   ```

> *(Optional)* The ARM translators (`waydroid_gaming/assets/translators/*.zip`) and `adb` (`waydroid_gaming/assets/bin/adb`) are already included in the repository. To also assemble the **100% offline** Qt6/Waydroid `.deb` bundle, place `.deb` dependencies in `packaging/offline_debs/` and `waydroid_gaming/assets/waydroid_debs/` before running `bash packaging/build_all.sh`.

---

### 5. Uninstalling / Removing Waydroid Gaming

1. **If installed via `.deb` (Ubuntu / Debian / Linux Mint / Kubuntu):**
   ```bash
   sudo apt purge -y waydroid-gaming
   sudo apt autoremove -y
   ```

2. **If installed via `.rpm` (Fedora / Ultramarine / Nobara):**
   ```bash
   sudo dnf remove -y waydroid-gaming
   ```

3. **If using the universal `AppImage`:**
   ```bash
   rm -f Waydroid_Gaming-x86_64.AppImage
   ```

4. **Remove user config, keymapper `.json` profiles, cache, and `polkit` / `sudoers` rules (optional):**
   ```bash
   rm -rf ~/.config/waydroid-gaming ~/.local/share/waydroid-gaming ~/.cache/waydroid-gaming
   sudo rm -f /etc/polkit-1/rules.d/50-waydroid-gaming.rules /etc/sudoers.d/waydroid-gaming
   ```

5. **Also remove Waydroid and Android container data (optional — deletes installed Android apps & games):**

   - **Ubuntu / Debian / Linux Mint / Kubuntu:**
     ```bash
     waydroid session stop || true
     sudo waydroid container stop || true
     sudo rm -rf /var/lib/waydroid ~/.local/share/waydroid ~/.local/share/applications/waydroid.*.desktop
     sudo apt purge -y waydroid
     sudo apt autoremove -y
     ```

   - **Fedora / Ultramarine / Nobara:**
     ```bash
     waydroid session stop || true
     sudo waydroid container stop || true
     sudo rm -rf /var/lib/waydroid ~/.local/share/waydroid ~/.local/share/applications/waydroid.*.desktop
     sudo dnf remove -y waydroid
     ```

   - **Universal `AppImage` / other distros (Arch, Manjaro, etc.):**
     ```bash
     waydroid session stop || true
     sudo waydroid container stop || true
     sudo rm -rf /var/lib/waydroid ~/.local/share/waydroid ~/.local/share/applications/waydroid.*.desktop
     ```
     Then uninstall the `waydroid` package with your distribution's package manager (this varies by distro, e.g. `sudo pacman -Rns waydroid` on Arch).

[⬆️ Back to top](#waydroid-gaming)

</details>
