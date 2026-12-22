"""CT.1 (22/12/2026): os catálogos do TQS que o Estructo mostra como os do TQS: cargas por código (TABCAR.DAT), tabelas de
cargas (NBR-6120-2018.DAT e ASCE-07-2016.DAT), treliças (ARMTRE.DAT) e vigotas metálicas (SECOES/PERFIS_LAJES/TUPER).
As fôrmas e os enchimentos (FABNER.DAT e ENCHTRE.DAT) têm leitor próprio em `catalogo_lajes`. Sem Qt, só leitura.

Os arquivos são do TQS e nunca entram no repositório. Cada um é procurado, nesta ordem, na instalação do usuário (a
pasta do critério `lajes_enchimento_pasta_tqs`) e na cópia particular do escritório (`biblioteca-padrao/catalogos-tqs`,
fora do git; a variável de ambiente `ESTRUCTO_CATALOGOS_TQS` aponta outra pasta, e vazia desliga a cópia).

Formatos em docs/inventario/TQS-TABCAR.md e TQS-CATALOGOS.md.
"""
from __future__ import annotations

import os
import struct
import sys
from dataclasses import dataclass, field
from pathlib import Path

from estructo.cargas import biblioteca as bc
from estructo.tqs.catalogo_lajes import _linhas, _numeros
from estructo.tqs.tabcar import TAMANHO_REGISTRO as _TAM_TABCAR
from estructo.unidades import KN_POR_TF

VARIAVEL_COPIA = "ESTRUCTO_CATALOGOS_TQS"
PASTA_COPIA = Path("biblioteca-padrao") / "catalogos-tqs"
TABELAS_DE_CARGAS = ("NBR-6120-2018.DAT", "ASCE-07-2016.DAT")
CARGAS_POR_CODIGO = "TABCAR.DAT"
TRELICAS = "ARMTRE.DAT"
VIGOTAS_METALICAS = tuple(f"Vigota_{e}.DWG" for e in ("0_80", "0_95", "1_25", "1_55", "1_95"))
# onde cada arquivo mora na instalação, a partir da pasta das fôrmas (…/SUPORTE/FORMAS)
_SUBPASTA = {**{n: Path("..") / "NORMAS" / "CARGAS" for n in TABELAS_DE_CARGAS},
             **{n: Path("SECOES") / "PERFIS_LAJES" / "TUPER" for n in VIGOTAS_METALICAS}}


# --- onde estão ---------------------------------------------------------------------------------------------------
def pasta_da_copia() -> Path | None:
    """A cópia particular dos catálogos (ver o cabeçalho), ou None se esta instalação não tem."""
    if VARIAVEL_COPIA in os.environ:
        candidatos = [Path(os.environ[VARIAVEL_COPIA])] if os.environ[VARIAVEL_COPIA] else []
    else:
        raizes = [Path(sys._MEIPASS)] if getattr(sys, "_MEIPASS", None) else []
        candidatos = [r / PASTA_COPIA for r in (*raizes, Path(__file__).resolve().parents[2])]
    return next((c for c in candidatos if c.is_dir()), None)


def localizar(nome: str, pasta: str | Path) -> Path | None:
    """O arquivo `nome` do catálogo: na instalação (`pasta` = a das fôrmas) ou na cópia particular; None se não há."""
    candidatos = [Path(pasta) / _SUBPASTA.get(nome, Path()) / nome] if str(pasta).strip() else []
    copia = pasta_da_copia()
    if copia is not None:
        candidatos.append(copia / nome)
    for c in candidatos:
        try:
            if c.is_file():
                return c
        except OSError:                                 # unidade de rede fora do ar: vale o próximo
            continue
    return None


def ler_bytes(nome: str, pasta: str | Path) -> bytes | None:
    caminho = localizar(nome, pasta)
    try:
        return caminho.read_bytes() if caminho is not None else None
    except OSError:
        return None


# --- cargas por código (TABCAR.DAT) --------------------------------------------------------------------------------
AREA, PAREDE, LINEAR, CONCENTRADA = range(4)
APLICACAO_CODIGO = {AREA: "por área", PAREDE: "parede (× altura)", LINEAR: "linear", CONCENTRADA: "concentrada"}
GRANDEZA_CODIGO = {AREA: "pressao", PAREDE: "pressao", LINEAR: "forca_por_comprimento", CONCENTRADA: "forca"}
TABELA_CODIGO = "Cargas por código"
UNIDADE_CODIGO = {AREA: "tf/m2", PAREDE: "tf/m2", LINEAR: "tf/m", CONCENTRADA: "tf"}


@dataclass(frozen=True)
class CargaCodigo:
    """Uma carga do catálogo por código: as duas parcelas na unidade interna (kN/m², kN/m ou kN)."""
    codigo: str
    descricao: str
    tipo: int
    permanente: float
    variavel: float
    permanente_tf: float                                # como no arquivo (tf/m², tf/m, tf)
    variavel_tf: float

    @property
    def grandeza(self) -> str:
        return GRANDEZA_CODIGO[self.tipo]

    @property
    def aplicacao(self) -> str:
        return APLICACAO_CODIGO[self.tipo]

    @property
    def unidade_arquivo(self) -> str:
        return UNIDADE_CODIGO[self.tipo]

    def parcelas(self) -> tuple[tuple[str, float, dict], ...]:
        """(natureza, valor interno, origem) de cada parcela não nula, para lançar no modelo."""
        return tuple((natureza, valor, {"arquivo": CARGAS_POR_CODIGO, "tabela": TABELA_CODIGO, "categoria": self.codigo,
                                        "descricao": self.descricao, "valor_arquivo": tf,
                                        "unidade_arquivo": self.unidade_arquivo})
                     for natureza, valor, tf in (("Permanente", self.permanente, self.permanente_tf),
                                                 ("Variável", self.variavel, self.variavel_tf)) if valor)


def ler_cargas_por_codigo(dados: bytes) -> list[CargaCodigo]:
    """TABCAR.DAT: registros de 128 bytes. O primeiro traz a quantidade de cada tipo (4 inteiros de 16 bits: área,
    parede, linear e concentrada) e o segundo, o registro onde cada tipo começa (contado de 1). O que fica fora desses
    trechos são cargas apagadas, que o TQS não mostra. (`tabcar.ler_tabcar` lê a tabela de um edifício e aceita
    todos os registros, porque o LDF pode citar qualquer um; aqui vale a lista como a tela do TQS mostra.)"""
    if len(dados) < 2 * _TAM_TABCAR or len(dados) % _TAM_TABCAR:
        raise ValueError(f"{CARGAS_POR_CODIGO}: tamanho inesperado ({len(dados)} bytes)")
    n = len(dados) // _TAM_TABCAR
    quantos, inicios = struct.unpack_from("<4h", dados, 0), struct.unpack_from("<4h", dados, _TAM_TABCAR)
    saida = []
    for tipo in range(4):
        for k in range(quantos[tipo]):
            r = inicios[tipo] + k
            if not 3 <= r <= n:
                raise ValueError(f"{CARGAS_POR_CODIGO}: o tipo {tipo} aponta o registro {r}, fora do arquivo")
            reg = dados[(r - 1) * _TAM_TABCAR:r * _TAM_TABCAR]
            if struct.unpack_from("<h", reg, 0)[0] != tipo:
                raise ValueError(f"{CARGAS_POR_CODIGO}: o registro {r} não é do tipo {tipo}")
            codigo, descricao = (reg[a:b].split(b"\0")[0].decode("cp1252", "replace").strip()
                                 for a, b in ((2, 12), (12, 52)))
            # números de 32 bits: 0,15 vem 0,150000006; seis casas devolvem o que foi digitado
            perm, var = (round(v, 6) for v in struct.unpack_from("<2f", reg, 52))
            saida.append(CargaCodigo(codigo, descricao, tipo, perm * KN_POR_TF, var * KN_POR_TF, perm, var))
    return saida


@dataclass(frozen=True)
class CatalogoCargas:
    """O que a janela de cargas oferece sem importar nada: as tabelas de norma e as cargas por código."""
    tabelas: tuple[bc.BibliotecaCargas, ...] = ()
    por_codigo: tuple[CargaCodigo, ...] = ()
    avisos: tuple[str, ...] = field(default_factory=tuple)

    @property
    def vazio(self) -> bool:
        return not self.tabelas and not self.por_codigo


def cargas(pasta: str | Path) -> CatalogoCargas:
    """Lê as tabelas de cargas e as cargas por código. Arquivo que não existe fica de fora sem aviso (o Estructo roda
    sem o TQS); arquivo ilegível vira aviso."""
    tabelas, por_codigo, avisos = [], [], []
    for nome in TABELAS_DE_CARGAS:
        caminho = localizar(nome, pasta)
        if caminho is None:
            continue
        try:
            tabelas.append(bc.ler_arquivo(caminho))
        except (OSError, ValueError) as erro:
            avisos.append(f"{nome}: {erro}")
    dados = ler_bytes(CARGAS_POR_CODIGO, pasta)
    if dados is not None:
        try:
            por_codigo = ler_cargas_por_codigo(dados)
        except ValueError as erro:
            avisos.append(str(erro))
    return CatalogoCargas(tuple(tabelas), tuple(por_codigo), tuple(avisos))


# --- treliças (ARMTRE.DAT) -----------------------------------------------------------------------------------------
@dataclass(frozen=True)
class TrelicaCatalogo:
    nome: str
    fabricante: str
    altura: float               # m
    base: float                 # m
    phi_superior: float         # mm
    phi_diagonal: float
    phi_inferior: float
    massa: float                # kg/m
    passo: float                # m


def ler_trelicas(conteudo: bytes | str) -> list[TrelicaCatalogo]:
    """ARMTRE.DAT: `[Fabricante]aço` e linhas `"nome",altura,base,ø superior,ø diagonal,ø inferior,kg/m,passo` (cm e
    mm)."""
    saida = []
    for n, secao, campos in _linhas(conteudo):
        h, base, sup, diag, inf, massa, passo = _numeros(n, campos, 7)
        saida.append(TrelicaCatalogo(campos[0], secao.split("]")[0].strip(), h / 100, base / 100, sup, diag, inf, massa,
                                     passo / 100))
    return saida


# --- vigotas metálicas (DWG da seção, com as propriedades em texto) --------------------------------------------------
@dataclass(frozen=True)
class VigotaMetalica:
    """Perfil de vigota metálica de laje mista, com as propriedades escritas no desenho da seção (cm, cm², cm⁴, kg/m).
    `vprd`: o valor VPRD do arquivo, sem unidade declarada (tf pela ordem de grandeza)."""
    nome: str
    fabricante: str
    altura: float
    largura: float
    alma: float                 # BFOL
    espessura_nominal: float
    espessura_calculo: float
    area: float
    inercia_x: float
    inercia_y: float
    massa: float
    vprd: float


def ler_vigota_metalica(dados: bytes, nome: str, fabricante: str = "Tuper") -> VigotaMetalica:
    from estructo.tqs import dwg_r10
    valores = {}
    for e in dwg_r10.entidades_r10(dwg_r10.conteudo(dados)):
        texto = dwg_r10.texto_r10(e) if e.tipo == 7 else None
        if texto and "=" in texto[3]:
            chave, _, v = texto[3].partition("=")
            try:
                valores[chave.strip().upper()] = float(v)
            except ValueError:
                continue
    faltam = [c for c in ("HP", "BNER", "BFOL", "ESPN", "ESPC", "AX", "IX", "IY", "PPM", "VPRD") if c not in valores]
    if faltam:
        raise ValueError(f"{nome}: sem {', '.join(faltam)} no desenho da seção")
    return VigotaMetalica(nome, fabricante, *(valores[c] for c in ("HP", "BNER", "BFOL", "ESPN", "ESPC", "AX", "IX", "IY",
                                                                  "PPM", "VPRD")))


@dataclass(frozen=True)
class CatalogoVigotas:
    trelicas: tuple[TrelicaCatalogo, ...] = ()
    metalicas: tuple[VigotaMetalica, ...] = ()
    avisos: tuple[str, ...] = field(default_factory=tuple)


def vigotas(pasta: str | Path) -> CatalogoVigotas:
    trelicas, metalicas, avisos = [], [], []
    dados = ler_bytes(TRELICAS, pasta)
    if dados is None:
        avisos.append(f"{TRELICAS} não encontrado")
    else:
        try:
            trelicas = ler_trelicas(dados)
        except ValueError as erro:
            avisos.append(f"{TRELICAS}: {erro}")
    for nome in VIGOTAS_METALICAS:
        dados = ler_bytes(nome, pasta)
        if dados is None:
            continue
        rotulo = nome.removesuffix(".DWG").replace("Vigota_", "Vigota ").replace("_", ",") + " mm"
        try:
            metalicas.append(ler_vigota_metalica(dados, rotulo))
        except ValueError as erro:
            avisos.append(str(erro))
    return CatalogoVigotas(tuple(trelicas), tuple(metalicas), tuple(avisos))
