# nuitka-project: --product-name=Katana ZERO ITA
# nuitka-project: --company-name=zWolfrost
# nuitka-project-set: PATCHER_VERSION = "1.4.0"
# nuitka-project: --product-version={PATCHER_VERSION}

# nuitka-project-if: {OS} == "Windows":
#   nuitka-project: --mode=onefile
#   nuitka-project: --include-windows-runtime-dlls=yes
#   nuitka-project: --output-filename=Katana_ZERO_ITA_v{PATCHER_VERSION}-win.exe
#   nuitka-project: --windows-console-mode=disable
#   nuitka-project: --windows-icon-from-ico=icon.png
# nuitka-project-else:
#   nuitka-project: --mode=app-dist
#   nuitka-project: --linux-create-installer
#   nuitka-project: --linux-installer-output=Katana_ZERO_ITA_v{PATCHER_VERSION}-linux.AppImage
#   nuitka-project: --linux-app-icon=icon.png
#   nuitka-project: --linux-app-license=MIT

# nuitka-project: --enable-plugin=pyside6
# nuitka-project: --noinclude-qt-plugins=egldeviceintegrations,iconengines,imageformats
# nuitka-project: --noinclude-qt-plugins=platformthemes,printsupport,tls,webview,xcbglintegrations
# nuitka-project: --noinclude-dlls=libQt6Network*
# nuitka-project: --noinclude-dlls=libQt6OpenGL*
# nuitka-project: --noinclude-dlls=libQt6Svg*
# nuitka-project: --noinclude-dlls=libQt6EglFS*
# nuitka-project: --windows-console-mode=disable

# nuitka-project: --nofollow-import-to=_hashlib
# nuitka-project: --noinclude-dlls=libcrypto*
# nuitka-project: --noinclude-dlls=libssl*

# nuitka-project: --nofollow-import-to=lingua
# nuitka-project: --nofollow-import-to=language_tool_python

# nuitka-project: --include-data-files=*.png=./

import os
import ssl
import sys
import urllib.error
import urllib.request
from pathlib import Path

from PySide6 import QtCore, QtGui, QtWidgets

import strindex
from strindex.filetypes.pe import SECTION_NAME

# Formato degli URL dei file di patch.
DOWNLOAD_ROOT = "https://raw.githubusercontent.com/zWolfrost/Katana-ZERO-Traduzione-Italiana/main/patches_v5/"
KZ_EXE_URL = DOWNLOAD_ROOT + "kz_exe.txt.gz"
KZ_DATAWIN_URL_FMT = DOWNLOAD_ROOT + "kz_datawin_{id}.txt.gz"

def download_if_needed(url: str) -> Path:
	""" Se non esiste già nella cartella attuale, scarica il file. """

	filename = Path(Path(url).name)

	if filename.is_file():
		print(f'Il file "{filename}" è già presente, salto il download.')
		return filename.absolute().as_posix()

	print(f'Scaricando "{filename}"...')

	try:
		return Path(urllib.request.urlretrieve(url)[0])
	except Exception as e:
		if (
			isinstance(e, urllib.error.URLError) and isinstance(e.reason, ssl.SSLError) and
			ssl._create_default_https_context is not ssl._create_unverified_context
		):
			print("Errore durante la verifica del certificato SSL; verifica disattivata.")
			ssl._create_default_https_context = ssl._create_unverified_context
			return download_if_needed(url)
		raise ValueError(f"Errore durante il download del file all'url \"{url}\": {e}") from e

def download_and_update_external_files(strindex_filepath: Path) -> None:
	kz_datawin_strindex = strindex.utils.Strindex.read(strindex_filepath)

	for i in range(kz_datawin_strindex.count):
		download_url = DOWNLOAD_ROOT + kz_datawin_strindex.strings[i]
		kz_datawin_strindex.strings[i] = download_if_needed(download_url).resolve().as_posix()
		kz_datawin_strindex.external[kz_datawin_strindex.strings[i]] = None

	kz_datawin_strindex.write(strindex_filepath)

def normalize_to_dir(path: str | Path) -> Path:
	""" Restituisci il percorso fino all'ultima cartella. """
	path = Path(path)
	return path if path.is_dir() else path.parent

def is_game_dir(game_dir: str | Path) -> bool:
	""" Controlla se i file di gioco da patchare esistono, e restituisci la cartella di gioco. """
	return all(filepath.is_file() for filepath in get_game_files(normalize_to_dir(game_dir)))

def get_possible_game_dir() -> Path | None:
	""" Restituisci il primo percorso valido per Katana ZERO.exe, o None se non esiste. """

	# Percorsi possibili per Katana ZERO.exe
	POSSIBLE_LOCATIONS = [
		"%programfiles(x86)%/Steam/steamapps/common/Katana ZERO",
		"%programfiles(x86)%/GOG Galaxy/Games/Katana ZERO",
		"~/.steam/steam/steamapps/common/Katana ZERO",
		*list(sys.argv)
	]

	for path in POSSIBLE_LOCATIONS:
		path = normalize_to_dir(os.path.expandvars(path))
		if is_game_dir(path):
			return path

	return None

def get_game_files(game_dir: Path) -> tuple[Path, Path]:
	""" Restituisci i percorsi dei file di gioco da patchare. """

	return tuple(game_dir / filename for filename in (
		"Katana ZERO.exe",
		"data.win"
	))

def remove(game_dir: str | Path) -> str:
	""" Rimuove la patch dai file di gioco, ripristinando i backup se esistono. """

	game_dir = normalize_to_dir(game_dir)

	strindex.utils.Progress.init_global_instance(1, priority=1)

	has_backup = False

	# Ripristina i file di gioco dai backup
	for filepath in get_game_files(game_dir):
		try:
			strindex.core.unpatch(filepath)
		except FileNotFoundError:
			pass
		else:
			has_backup = True

	# Rimuovi i file di backup rimanenti per sicurezza
	for path in game_dir.glob("*.bak"):
		if path.is_file():
			path.unlink()

	# Se non sono stati trovati backup, emetti un'eccezione
	if not has_backup:
		raise FileNotFoundError(
			"Nessun backup trovato. "
			"Se credi sia un errore, per favore verifica i file di gioco tramite Steam, "
			"o reinstalla il gioco da capo."
		)

	return "I file che avevano backup esistenti sono stati ripristinati, e i backup sono stati rimossi."

def patch(game_dir: str | Path) -> str:
	""" Rimuovi la patch (se già presente) e poi (ri)applicala. """

	game_dir = normalize_to_dir(game_dir)

	strindex.utils.Progress.init_global_instance(24, priority=1)

	kz_exe_filepath, kz_datawin_filepath = get_game_files(game_dir)

	# Controlla se la patch è già stata applicata
	if SECTION_NAME.ljust(8, b"\x00") in kz_exe_filepath.read_bytes():
		raise ValueError("La patch è stata già applicata in precedenza.")

	strindex.utils.Progress.global_instance()

	# Scarica il file di patch strindex per Katana ZERO.exe
	try:
		kz_exe_strindex_filepath = download_if_needed(KZ_EXE_URL)
		strindex.utils.Progress.global_instance()
	except urllib.error.HTTPError as e:
		if e.code == 404:
			e.msg = (
				'File di patch per "Katana ZERO.exe" non trovato. '
				"Assicurati di avere la versione più recente di questo programma."
			)
		raise

	# Patcha Katana ZERO.exe
	strindex.core.patch(kz_exe_filepath, kz_exe_strindex_filepath, None)

	print('Il file "Katana ZERO.exe" è stato patchato con successo.')

	# Calcola l'hash di data.win
	datawin_hash = strindex.utils.FileBuffer.read(kz_datawin_filepath).hash
	strindex.utils.Progress.global_instance()

	# Scarica il file di patch strindex giusto per data.win
	try:
		kz_datawin_strindex_filepath = download_if_needed(KZ_DATAWIN_URL_FMT.format(id=datawin_hash))
		strindex.utils.Progress.global_instance()

		download_and_update_external_files(kz_datawin_strindex_filepath)
		strindex.utils.Progress.global_instance()
	except urllib.error.HTTPError as e:
		if e.code == 404:
			return (
				'File di patch per "data.win" non trovati. '
				"La traduzione è stata applicata ma alcune lettere potrebbero avere accenti sbagliati. "
				"Assicurati di avere la versione più recente del gioco E di questo programma."
			)
		raise

	# Patcha data.win
	strindex.core.patch(kz_datawin_filepath, kz_datawin_strindex_filepath, None)

	print('Il file "data.win" è stato patchato con successo.')

	return "Patch completata con successo."

class KatanaZeroPatchGUI(strindex.gui.MainStrindexGUI):
	def setup(self):
		SELF_LOCATION = Path(__file__).parent.absolute()

		logo_pixmap = QtGui.QPixmap((SELF_LOCATION / "header.png").resolve().as_posix(), "PNG") \
			.scaled(400, 200, QtCore.Qt.AspectRatioMode.KeepAspectRatio)
		logo_label = QtWidgets.QLabel(pixmap=logo_pixmap, alignment=QtCore.Qt.AlignmentFlag.AlignCenter)
		self._widgets.append(logo_label)
		self.create_padding(1)

		dir_edit = self.create_selection(
			"Inserisci il percorso della cartella di gioco.",
			"Seleziona Cartella",
			lambda: self.browse_directories("Seleziona la cartella di gioco")
		)[0]

		self.create_action_button(text="Esegui Patch", progress_text="Patch in corso... %p%", callback=patch)
		self.create_action_button(text="Rimuovi Patch", progress_text="Rimozione... %p%", callback=remove)

		description = QtWidgets.QLabel(
			"Made with ♥ by <a href='https://github.com/zWolfrost'>Luca Russo</a>. "
			"Per dettagli aggiuntivi, riferirsi a "
			"<a href='https://github.com/zWolfrost/Katana-ZERO-Traduzione-Italiana'>questa pagina</a>."
		)
		description.setOpenExternalLinks(True)
		self._widgets.append(description)
		self.create_padding(1)

		self.create_grid_layout(2).setColumnStretch(0, 1)

		self.setWindowTitle("Katana ZERO - Traduzione Italiana")
		self.setWindowIcon(QtGui.QIcon((SELF_LOCATION / "icon.png").resolve().as_posix()))

		self.set_custom_appearance()
		self.set_custom_size()
		self.resize(800, 0)

		dir_edit.setText(dir.absolute().as_posix() if (dir := get_possible_game_dir()) else "")

	def update_action_button(self):
		enabled = is_game_dir(self._required[0].text())
		for widget in self._actions:
			widget.setEnabled(enabled)

	def keyPressEvent(self, _):
		pass

if __name__ == "__main__":
	KatanaZeroPatchGUI().exec_and_exit()
