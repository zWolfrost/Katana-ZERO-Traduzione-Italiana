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

# nuitka-project-set: GUI = True

# nuitka-project-if: {GUI}:
#   nuitka-project: --enable-plugin=pyside6
#   nuitka-project: --noinclude-qt-plugins=egldeviceintegrations,iconengines,imageformats
#   nuitka-project: --noinclude-qt-plugins=platformthemes,printsupport,tls,webview,xcbglintegrations
#   nuitka-project: --noinclude-dlls=libQt6Network*
#   nuitka-project: --noinclude-dlls=libQt6OpenGL*
#   nuitka-project: --noinclude-dlls=libQt6Svg*
#   nuitka-project: --noinclude-dlls=libQt6EglFS*
#   nuitka-project: --windows-console-mode=disable
# nuitka-project-else:
#   nuitka-project: --nofollow-import-to=PySide6
#   nuitka-project: --windows-console-mode=force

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

import pyxdelta
import strindex

# Formato degli URL dei file di patch.
DOWNLOAD_ROOT = "https://raw.githubusercontent.com/zWolfrost/Katana-ZERO-Traduzione-Italiana/main/patches/"
KZ_EXE_STRINDEX_URL = DOWNLOAD_ROOT + "kz_exe5.gz"
DATAWIN_XDELTA_URL_FMT = DOWNLOAD_ROOT + "datawin_{id}.xdelta"

def get_file_hash(file: str) -> str:
	""" Restituisci il CRC32 del file. """
	return strindex.utils.FileBuffer.read(file).hash

def get_file_bak_filepath(file: str) -> str:
	""" Usa il CRC32 del file per creare un filename di backup unico. """
	return file + strindex.utils.FileBuffer.read(file).hash_backup_suffix

def download_if_needed(url: str) -> str:
	""" Se non esiste già nella cartella attuale, scarica il file. """

	filename = Path(url).name
	filepath = Path(filename)

	if filepath.is_file():
		print(f'Il file "{filename}" è già presente, salto il download.')
		return filepath.absolute().as_posix()

	print(f'Scaricando "{filename}"...')

	try:
		return urllib.request.urlretrieve(url)[0]
	except Exception as e:
		if (
			isinstance(e, urllib.error.URLError) and isinstance(e.reason, ssl.SSLError) and
			ssl._create_default_https_context is not ssl._create_unverified_context
		):
			print("Errore durante la verifica del certificato SSL; verifica disattivata.")
			ssl._create_default_https_context = ssl._create_unverified_context
			return download_if_needed(url)
		raise ValueError(f"Errore durante il download del file all'url \"{url}\": {e}") from e

def get_possible_kz_location() -> str | None:
	""" Restituisci il primo percorso valido per Katana ZERO.exe, o None se non esiste. """

	# Percorsi possibili per Katana ZERO.exe
	POSSIBLE_LOCATIONS = [
		"%programfiles(x86)%/Steam/steamapps/common/Katana ZERO/Katana ZERO.exe",
		"%programfiles(x86)%/GOG Galaxy/Games/Katana ZERO/Katana ZERO.exe",
		"~/.steam/steam/steamapps/common/Katana ZERO/Katana ZERO.exe"
	]

	for path in POSSIBLE_LOCATIONS:
		path = Path(os.path.expandvars(path)).expanduser()
		if path.is_file():
			return path.resolve().as_posix()
	return None

def get_game_dir(katanazero_filepath: str) -> str:
	""" Controlla se i file di gioco da patchare esistono, e restituisci la cartella di gioco. """

	game_dir = Path(katanazero_filepath).parent.resolve().as_posix()

	for filepath in get_game_files(game_dir):
		filepath = Path(filepath)
		if not filepath.is_file():
			raise FileNotFoundError(f'File "{filepath.name}" non trovato.')

	return game_dir

def get_game_files(game_dir: str) -> tuple[str, str]:
	""" Restituisci i percorsi dei file di gioco da patchare. """

	return tuple((Path(game_dir) / filename).resolve().as_posix() for filename in (
		"Katana ZERO.exe",
		"data.win"
	))

def remove(game_dir: str) -> str:
	""" Rimuove la patch dai file di gioco, ripristinando i backup se esistono. """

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
	for path in Path(game_dir).glob("*.bak"):
		if path.is_file():
			path.unlink()

	# Se non sono stati trovati backup, emetti un'eccezione
	if not has_backup:
		raise FileNotFoundError(
			"Nessun backup trovato. "
			"Se hai già rimosso la patch, ignora questo messaggio."
		)

	return "I file che avevano backup esistenti sono stati ripristinati, e i backup sono stati rimossi."

def remove_and_patch(game_dir: str) -> str:
	""" Rimuovi la patch (se già presente) e poi (ri)applicala. """

	katanazero_filepath, datawin_filepath = get_game_files(game_dir)

	strindex.utils.Progress.init_global_instance(16, priority=1)

	# Rimuovi la patch precedente (se esiste)
	try:
		remove(game_dir)
	except FileNotFoundError:
		print("Nessuna patch precedente da rimuovere.")
	else:
		print("Patch precedente rimossa con successo.")

	strindex.utils.Progress.global_instance()

	# Scarica il file di patch strindex per Katana ZERO.exe
	try:
		katanazero_strindex_filepath = download_if_needed(KZ_EXE_STRINDEX_URL)
	except urllib.error.HTTPError as e:
		if e.code == 404:
			e.msg = (
				'File di patch per "Katana ZERO.exe" non trovato. '
				"Assicurati di avere la versione più recente di questo programma."
			)
		raise

	strindex.utils.Progress.global_instance()

	# Patcha Katana ZERO.exe
	try:
		strindex.core.patch(katanazero_filepath, katanazero_strindex_filepath, None)
	except ValueError as e:
		if ".strdex" in str(e):
			raise ValueError(
				"La patch è stata già applicata in precedenza, e nessun backup è stato trovato. "
				"Se credi sia un errore, per favore verifica i file di gioco tramite Steam, "
				"o reinstalla il gioco da capo."
			) from None
		raise

	print('Il file "Katana ZERO.exe" è stato patchato con successo.')

	# Calcola l'hash di data.win
	datawin_xdelta_id = get_file_hash(datawin_filepath)

	strindex.utils.Progress.global_instance()

	# Scarica il file xdelta giusto per data.win
	try:
		datawin_xdelta_filepath = download_if_needed(DATAWIN_XDELTA_URL_FMT.format(id=datawin_xdelta_id))
	except urllib.error.HTTPError as e:
		if e.code == 404:
			return (
				'File di patch per "data.win" non trovato. '
				"La traduzione è stata applicata ma alcune lettere potrebbero avere accenti sbagliati. "
				"Assicurati di avere la versione più recente del gioco E di questo programma."
			)
		raise

	strindex.utils.Progress.global_instance()

	# Crea un backup di data.win
	datawin_bak_filepath = datawin_filepath + ".bak"
	Path(datawin_filepath).rename(datawin_bak_filepath)

	# Patcha data.win
	pyxdelta.decode(datawin_bak_filepath, datawin_xdelta_filepath, datawin_filepath)
	print('Il file "data.win" è stato patchato con successo.')

	strindex.utils.Progress.global_instance()

	# Rinomina il backup di data.win
	Path(datawin_bak_filepath).rename(get_file_bak_filepath(datawin_filepath))

	strindex.utils.Progress.global_instance()

	return "Patch completata con successo."

if strindex.gui is not None:
	from PySide6 import QtCore, QtGui, QtWidgets

	class KatanaZeroPatchGUI(strindex.gui.MainStrindexGUI):
		def setup(self):
			SELF_LOCATION = Path(__file__).parent.absolute()

			logo_pixmap = QtGui.QPixmap((SELF_LOCATION / "header.png").resolve().as_posix(), "PNG") \
				.scaled(400, 200, QtCore.Qt.AspectRatioMode.KeepAspectRatio)
			logo_label = QtWidgets.QLabel(pixmap=logo_pixmap, alignment=QtCore.Qt.AlignmentFlag.AlignCenter)
			self._widgets.append(logo_label)
			self.create_padding(1)

			line_edit = self.create_file_selection(
				line_text="Inserisci il percorso del file eseguibile di Katana ZERO (Katana ZERO.exe)",
				button_text="Seleziona file"
			)[0]

			self.create_action_button(
				text="Esegui Patch",
				progress_text="Patch in corso... %p%",
				callback=lambda f: remove_and_patch(get_game_dir(f)),
			)

			self.create_action_button(
				text="Rimuovi Patch",
				progress_text="Rimozione... %p%",
				callback=lambda f: remove(get_game_dir(f)),
			)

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

			line_edit.setText(get_possible_kz_location() or "")

if __name__ == "__main__":
	if strindex.gui is not None:
		sys.exit(KatanaZeroPatchGUI().exec())
	else:
		game_dir = get_game_dir(sys.argv[0])

		try:
			remove(game_dir)
			print("Patch precedente rimossa con successo.")
		except FileNotFoundError:
			remove_and_patch(game_dir)

		input("Premi invio per chiudere il programma...")
