# -*- mode: python -*-
# Empacotamento do Estructo para Windows (G15.1, 28/11/2026). Uso: instalador\construir.ps1 (não chamar à mão).
# PyInstaller em modo pasta (onedir): abre mais rápido que o arquivo único e o Inno Setup instala a pasta inteira.
# Licença do PyInstaller: GPL-2.0 com exceção do bootloader, que permite distribuir o executável fechado
# (docs/inventario/LICENCAS.md).
import os as _os
import sys as _sys

from PyInstaller.utils.hooks import collect_data_files, collect_submodules

_sys.path.insert(0, _os.path.abspath(".."))     # collect_submodules("estructo") precisa achar o pacote a partir daqui
_sys.path.insert(0, _os.path.abspath("."))
from pacotes import pacote_inteiro

dados = []
for pacote in ("estructo", "estructo_ui", "ezdxf", "reportlab", "ifcopenshell", "vtkmodules"):
    dados += collect_data_files(pacote)
# versão gravada no build (estructo/versao.py, ler_versao_empacotada); a cópia instalada não tem git
dados += [("../estructo/versao_empacotada.json", "estructo")]
# G15.3: licenças das bibliotecas (as LGPL pedem o aviso junto do programa), exemplo e os módulos da ida ao TQS
dados += [("../LICENSE", "."), ("../docs/inventario/LICENCAS.md", "."),
          ("../exemplos/Edificio-exemplo-completo.estr", "exemplos"), ("../tools/tqs_ponte/*.py", "tools/tqs_ponte")]
# G15.3: o Mitsuba e o Dr.Jit carregam os módulos e as DLLs por nome, e o empacotador não os acha sozinho (instalador/pacotes.py)
binarios, ocultos = [], []
for pacote in ("mitsuba", "drjit"):
    _d, _b, _h = pacote_inteiro(pacote)
    dados, binarios, ocultos = dados + _d, binarios + _b, ocultos + _h

# G15.3 (02/01/2027): o que é particular do escritório (biblioteca-padrao/: carimbo, fontes licenciadas, detalhes e
# catálogos do TQS) só entra com ESTRUCTO_COM_BIBLIOTECA=1 (construir.ps1 -ComBiblioteca), nas máquinas do escritório.
# Sem isso, o instalador para outras pessoas levaria esses arquivos em silêncio quando gerado na cópia do Rodrigo.
COM_BIBLIOTECA = _os.environ.get("ESTRUCTO_COM_BIBLIOTECA") == "1"


def _particular(nome):
    return COM_BIBLIOTECA and _os.path.exists("../biblioteca-padrao/" + nome)


# 07/12/2026: o template do escritório (carimbo com logotipo, notas de fôrmas) vem da pasta particular
# biblioteca-padrao/ da cópia local (fora do git, o repositório é público); sem ele, o instalador sai sem o template
if _particular("template-escritorio.dxf"):
    dados += [("../biblioteca-padrao/template-escritorio.dxf", "biblioteca-padrao")]
if _particular("tarja-nao-liberado.dxf"):
    dados += [("../biblioteca-padrao/tarja-nao-liberado.dxf", "biblioteca-padrao")]
if _particular("localizacao.txt"):         # link do QR do carimbo
    dados += [("../biblioteca-padrao/localizacao.txt", "biblioteca-padrao")]
if _particular("fontes"):                  # fontes do escritório (licença)
    dados += [("../biblioteca-padrao/fontes", "biblioteca-padrao/fontes")]
if _particular("catalogos-tqs"):           # catálogos do TQS (CT.1)
    dados += [("../biblioteca-padrao/catalogos-tqs", "biblioteca-padrao/catalogos-tqs")]
# DT.1 (decisão do Eng. Rodrigo de 07/12/2026): a biblioteca padrão de detalhes típicos do escritório vem da pasta
# privada biblioteca-padrao/ da cópia local (fora do git, o repositório é público); sem ela, o instalador sai sem
if _particular("detalhes-tipicos-padrao.estructo-detalhes.json"):
    dados += [("../biblioteca-padrao/detalhes-tipicos-padrao.estructo-detalhes.json", "biblioteca-padrao")]

# Núcleo compilado em Rust (ADR-0017): vai junto quando construir.ps1 o compilou; sem ele, o Python de referência
import importlib.util as _iu
_nucleo = ["estructo_nucleo"] if _iu.find_spec("estructo_nucleo") else []

a = Analysis(
    ["../app.py"],
    pathex=[".."],
    binaries=binarios,
    datas=dados,
    hiddenimports=collect_submodules("estructo") + collect_submodules("estructo_ui") + collect_submodules("vtkmodules")
    + _nucleo + ocultos + ["_rl_accel"]     # EM.13: o acelerador do reportlab, importado por nome dentro de um try
    + ["scipy._external.array_api_compat.numpy." + m for m in ("fft", "linalg")],   # o SciPy os importa por nome montado
    excludes=["tkinter", "pytest", "hypothesis", "pytestqt"],
    noarchive=False,
)
pyz = PYZ(a.pure)
exe = EXE(pyz, a.scripts, [], exclude_binaries=True, name="Estructo", console=False,
          icon="../estructo_ui/recursos/estructo.ico" if __import__("os").path.exists("../estructo_ui/recursos/estructo.ico") else None)
coll = COLLECT(exe, a.binaries, a.datas, name="Estructo")
