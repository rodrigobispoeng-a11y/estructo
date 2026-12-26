# -*- mode: python -*-
# Empacotamento do Estructo para Windows (G15.1, 28/11/2026). Uso: instalador\construir.ps1 (não chamar à mão).
# PyInstaller em modo pasta (onedir): abre mais rápido que o arquivo único e o Inno Setup instala a pasta inteira.
# Licença do PyInstaller: GPL-2.0 com exceção do bootloader, que permite distribuir o executável fechado
# (docs/inventario/LICENCAS.md).
from PyInstaller.utils.hooks import collect_data_files, collect_submodules

dados = []
for pacote in ("estructo", "estructo_ui", "ezdxf", "reportlab", "ifcopenshell", "vtkmodules"):
    dados += collect_data_files(pacote)
# versão gravada no build (estructo/versao.py, ler_versao_empacotada); a cópia instalada não tem git
dados += [("../estructo/versao_empacotada.json", "estructo")]
# 07/12/2026: o template do escritório (carimbo com logotipo, notas de fôrmas) vem da pasta particular
# biblioteca-padrao/ da cópia local (fora do git, o repositório é público); sem ele, o instalador sai sem o template
if __import__("os").path.isfile("../biblioteca-padrao/template-escritorio.dxf"):
    dados += [("../biblioteca-padrao/template-escritorio.dxf", "biblioteca-padrao")]
if __import__("os").path.isfile("../biblioteca-padrao/tarja-nao-liberado.dxf"):
    dados += [("../biblioteca-padrao/tarja-nao-liberado.dxf", "biblioteca-padrao")]
if __import__("os").path.isfile("../biblioteca-padrao/localizacao.txt"):         # link do QR do carimbo
    dados += [("../biblioteca-padrao/localizacao.txt", "biblioteca-padrao")]
if __import__("os").path.isdir("../biblioteca-padrao/fontes"):                  # fontes do escritório (licença)
    dados += [("../biblioteca-padrao/fontes", "biblioteca-padrao/fontes")]
if __import__("os").path.isdir("../biblioteca-padrao/catalogos-tqs"):           # catálogos do TQS (CT.1)
    dados += [("../biblioteca-padrao/catalogos-tqs", "biblioteca-padrao/catalogos-tqs")]
# DT.1 (decisão do Eng. Rodrigo de 07/12/2026): a biblioteca padrão de detalhes típicos do escritório vem da pasta
# privada biblioteca-padrao/ da cópia local (fora do git, o repositório é público); sem ela, o instalador sai sem
import os as _os
if _os.path.isfile("../biblioteca-padrao/detalhes-tipicos-padrao.estructo-detalhes.json"):
    dados += [("../biblioteca-padrao/detalhes-tipicos-padrao.estructo-detalhes.json", "biblioteca-padrao")]

# Núcleo compilado em Rust (ADR-0017): vai junto quando construir.ps1 o compilou; sem ele, o Python de referência
import importlib.util as _iu
_nucleo = ["estructo_nucleo"] if _iu.find_spec("estructo_nucleo") else []

a = Analysis(
    ["../app.py"],
    pathex=[".."],
    datas=dados,
    hiddenimports=collect_submodules("estructo") + collect_submodules("estructo_ui") + collect_submodules("vtkmodules")
    + _nucleo + ["_rl_accel"],     # EM.13: o acelerador do reportlab, importado por nome dentro de um try
    excludes=["tkinter", "pytest", "hypothesis", "pytestqt"],
    noarchive=False,
)
pyz = PYZ(a.pure)
exe = EXE(pyz, a.scripts, [], exclude_binaries=True, name="Estructo", console=False,
          icon="../estructo_ui/recursos/estructo.ico" if __import__("os").path.exists("../estructo_ui/recursos/estructo.ico") else None)
coll = COLLECT(exe, a.binaries, a.datas, name="Estructo")
