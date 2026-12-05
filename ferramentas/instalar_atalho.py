import shutil
import subprocess
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
ASSETS = RAIZ / "src" / "oinc" / "assets"
DADOS = Path.home() / ".local" / "share"

ATALHO = f"""[Desktop Entry]
Type=Application
Name=Oinc
GenericName=Finanças pessoais
Comment=Organize seus gastos, planos e cofrinhos
Exec={RAIZ / ".venv" / "bin" / "oinc"}
Path={RAIZ}
Icon=oinc
Terminal=false
Categories=Office;Finance;
Keywords=financas;finanças;gastos;dinheiro;porquinho;
StartupNotify=true
StartupWMClass=com.appveyor.flet
"""


def main() -> None:
    icones = DADOS / "icons" / "hicolor"
    for pasta, origem, nome in (("scalable", "icone.svg", "oinc.svg"), ("512x512", "icon.png", "oinc.png")):
        destino = icones / pasta / "apps"
        destino.mkdir(parents=True, exist_ok=True)
        shutil.copy(ASSETS / origem, destino / nome)
    aplicativos = DADOS / "applications"
    aplicativos.mkdir(parents=True, exist_ok=True)
    caminho = aplicativos / "oinc.desktop"
    caminho.write_text(ATALHO, encoding="utf-8")
    caminho.chmod(0o755)
    for comando in (["update-desktop-database", str(aplicativos)], ["gtk-update-icon-cache", "-f", "-t", str(icones)]):
        if shutil.which(comando[0]):
            subprocess.run(comando, check=False, capture_output=True)
    print(f"Atalho criado em {caminho}")


if __name__ == "__main__":
    main()
