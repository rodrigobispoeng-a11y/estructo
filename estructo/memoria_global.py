"""Pórtico e vigas do último processamento global guardados entre processamentos (PG.56, item 4 do 3º ranking de
desempenho, 13/12/2026). Sem Qt.

Num 2º processamento sem nenhuma mudança no modelo, o global refazia o pórtico (OBRA-3: 20 s) e as grelhas e vigas de
todas as plantas (42 s) para chegar aos mesmos números; só os lances de pilar tinham memória (G3,
`pilares.memoria_lances`). Aqui o pórtico resolvido e o processamento das vigas de cada planta ficam em disco, fora do
projeto, e voltam no global seguinte se o modelo e o programa forem os mesmos.

A regra é a do G3 (nenhum acerto falso; na dúvida, recalcula):
- a chave é o SHA-256 do conteúdo EXATO do modelo (`conteudo_do_modelo`: o edifício e os demais dados do projeto, com
  valores, tipos, classes e ordem das listas como estão, sem a normalização do hash das revisões), da impressão do
  código (`memoria_lances.impressao_do_codigo`: fontes de `estructo`, núcleo compilado, versões) e do modo da rodada
  (processos, passos). Fora do conteúdo só o que o hash das revisões já trata como documentação e desenho (D-16):
  `processamento.FORA_DA_ASSINATURA` no edifício (menos os perfis de cabo, que ficam por cautela),
  `CAMPOS_DE_DESENHO`, a contagem `revisao` dos elementos e dos pavimentos e, nos pavimentos, os cabos em planta que
  o «Gerar detalhamento» acrescenta depois do global (`processamento.FORA_DA_ANALISE`, RR.12: nem o pórtico nem as
  grelhas e vigas os leem; a punção, que os lê, não fica nesta memória);
- o pórtico guardado é o MESMO arquivo que o processamento usou: com processos, ele já volta do processo dele por
  arquivo (PG.55) e esse arquivo passa à memória; sem processos, o pórtico só é guardado se o pickle dele voltar igual
  (conteúdo igual ao do original e pickle estável, `_pickle_que_volta_igual`);
- as vigas de cada planta só são guardadas se o pickle voltar igual (a mesma regra), planta a planta; uma planta com
  erro, um pórtico com erro ou uma rodada cancelada não guardam nada;
- qualquer leitura que falhe (arquivo ausente, truncado, de outro formato ou de outra chave) recalcula;
- gravação atômica (arquivo temporário + troca de nome).

Pasta: `ESTRUCTO_MEMORIA_GLOBAL` no ambiente (vazio desliga); sem ela, %LOCALAPPDATA%\\EstructoCalc\\Estructo\\
memoria-global no Windows e ~/.cache/estructo/memoria-global nos demais. Fica só o mais recente até `LIMITE_BYTES` (um
pórtico da OBRA-7 tem ~1,4 GB).
"""
from __future__ import annotations

import copyreg
import hashlib
import os
import pickle
import re
import shutil
import sys
import tempfile
import time
from dataclasses import fields, is_dataclass
from pathlib import Path

from estructo import processos_trabalho as _pt

FORMATO = b"estructo-global-2\n"        # 2 (RR.14): as vigas levam os erros de modelo das plantas
LIMITE_BYTES = 4_000_000_000
PORTICO, VIGAS = "portico", "vigas"
_PROJETO_FORA = ("edificios", "registro_ia", "revisao", "objetos_parametricos")      # os mesmos de `execucao_global.chave_do_portico`
_LISTAS_DE_ELEMENTOS = ("vigas", "lajes", "aberturas", "bordos", "furos_viga", "escadas", "blocos", "muros",
                        "sapatas", "tubuloes", "vigas_alavanca", "cortinas", "sondagens", "consolos")    # as de `revisoes._sem_revisao`


def pasta() -> Path | None:
    """Pasta da memória, ou None quando desligada."""
    v = os.environ.get("ESTRUCTO_MEMORIA_GLOBAL")
    if v is not None:
        return Path(v) if v.strip() else None
    if sys.platform == "win32" and os.environ.get("LOCALAPPDATA"):
        return Path(os.environ["LOCALAPPDATA"]) / "EstructoCalc" / "Estructo" / "memoria-global"
    return Path(os.environ.get("XDG_CACHE_HOME") or Path.home() / ".cache") / "estructo" / "memoria-global"


# --- conteúdo exato do modelo -----------------------------------------------------------------------------------------

_SIMPLES = frozenset({str, float, int, bool, type(None), bytes, complex})
_CAMPOS: dict[type, tuple[str, tuple[str, ...]]] = {}      # R.14: classe de dado → (nome completo, campos)


def _da_classe(tipo: type) -> tuple[str, tuple[str, ...]]:
    c = _CAMPOS.get(tipo)
    if c is None:
        c = _CAMPOS[tipo] = (tipo.__module__ + "." + tipo.__qualname__, tuple(f.name for f in fields(tipo)))
    return c


def _puro(x):
    """`x` em tipos simples para o pickle da chave: classe de dado vira (nome completo da classe, {campo: valor}); listas,
    tuplas e dicionários mantêm o tipo e a ordem; o resto (números, textos, None, arrays) fica como está."""
    tipo = type(x)
    if tipo in _SIMPLES:
        return x
    if tipo in _CAMPOS or (is_dataclass(x) and not isinstance(x, type)):
        nome, campos = _da_classe(tipo)
        return nome, {c: _puro(getattr(x, c)) for c in campos}
    if isinstance(x, (list, tuple)):
        return type(x)(_puro(v) for v in x) if type(x) in (list, tuple) else (type(x).__qualname__, [_puro(v) for v in x])
    if isinstance(x, dict):
        return {k: _puro(v) for k, v in x.items()}
    if isinstance(x, (set, frozenset)):
        return (type(x).__qualname__, sorted((_puro(v) for v in x), key=repr))
    return x


def _sem_desenho(classe_e_campos, fora=()):
    """(classe, campos) de um elemento ou pavimento sem os campos de desenho (D-16), sem a contagem `revisao` e sem
    `fora`; nas exceções do pavimento-tipo, também sem os campos de desenho (como `processamento.sem_desenho`)."""
    from estructo.processamento import CAMPOS_DE_DESENHO
    classe, campos = classe_e_campos
    limpo = {k: v for k, v in campos.items() if k not in CAMPOS_DE_DESENHO and k != "revisao" and k not in fora and (v or k not in ("cargas_3d", "flambagem", "semirrigidas"))}
    if isinstance(limpo.get("excecoes"), dict):
        limpo["excecoes"] = {k: ({c: x for c, x in v.items() if c not in CAMPOS_DE_DESENHO} if isinstance(v, dict) else v)
                             for k, v in limpo["excecoes"].items()}
    return classe, limpo


def conteudo_do_modelo(projeto, edificio) -> bytes | None:
    """O pickle do conteúdo exato que o global lê: o edifício sem a documentação (`FORA_DA_ASSINATURA`, menos os perfis
    de cabo) e sem os campos de desenho e as revisões dos elementos e pavimentos, mais os demais dados do projeto (sem os
    outros edifícios). None quando não se converte (então nada é lido nem guardado)."""
    from estructo.aco import biblioteca
    from estructo.processamento import FORA_DA_ASSINATURA, sem_opcoes_de_desenho
    edificio = sem_opcoes_de_desenho(edificio)
    try:
        biblioteca.sincronizar(projeto)                                          # BP.1
        fora = (set(FORA_DA_ASSINATURA) - {"perfis_cabos"}) | {"familias_consolo"}   # P.12e1c: o global não lê o consolo
        # R.14: o que fica fora da chave (os documentos são quase todo o edifício detalhado) nem se converte
        classe, nomes = _da_classe(type(edificio))
        campos = {k: _puro(getattr(edificio, k)) for k in nomes if k not in fora}
        campos["pilares"] = [_sem_desenho(p) for p in campos.get("pilares", [])]
        if barras := campos.pop("barras_metalicas", None):               # MET.20c
            campos["barras_metalicas"] = [_sem_desenho(b) for b in barras]
        if nos := campos.pop("nos_metalicos", None):                     # MET.20g
            campos["nos_metalicos"] = [_sem_desenho(n) for n in nos]
        if planos := campos.pop("cargas_de_plano", None):                # MET.35
            campos["cargas_de_plano"] = [_sem_desenho(c) for c in planos]
        from estructo.cargas.guarda_corpos import lidas_pelo_calculo
        if macros := lidas_pelo_calculo(edificio):                       # AS.5
            campos["macros_no_calculo"] = _puro(macros)
        if edificio.conjuntos_metalicos:                                 # AS.9f: as cargas que o steel deck põe nas vigas e barras
            from estructo.modelo import cargas_steel_deck as csd
            cargas, falhas = csd.do_edificio(edificio)
            if cargas or falhas:
                campos["cargas_steel_deck"] = _puro((cargas, falhas))
            from estructo.analitico import carga_concentrada_piso
            if concentradas := carga_concentrada_piso.para_a_chave(edificio):          # AS.9i5
                campos["carga_concentrada_piso"] = _puro(concentradas)
            from estructo.modelo import cargas_da_calha
            if calhas := cargas_da_calha.assinatura(edificio):           # AS.9p
                campos["cargas_da_calha"] = calhas
            from estructo.modelo import vigas_mistas
            if mistas := vigas_mistas.assinatura(edificio):              # AS.9g
                campos["vigas_mistas"] = mistas
                from estructo.aco import barras_viga_mista
                if barras := barras_viga_mista.assinatura(edificio):     # AS.9l5
                    campos["barras_viga_mista"] = barras
        pavs = []
        from estructo.processamento import FORA_DA_ANALISE
        for p in campos.get("pavimentos", []):
            c, d = _sem_desenho(p, FORA_DA_ANALISE)      # RR.12: sem os cabos em planta (só punção e desenho)
            for nome in _LISTAS_DE_ELEMENTOS:
                if isinstance(d.get(nome), list):
                    d[nome] = [_sem_desenho(x) for x in d[nome]]
            pavs.append((c, d))
        campos["pavimentos"] = pavs
        resto = {f.name: _puro(getattr(projeto, f.name)) for f in fields(projeto) if f.name not in _PROJETO_FORA}
        return _pickle_sem_identidade(((classe, campos), resto))
    except Exception:                    # noqa: BLE001 (conteúdo que não converte: recalcula)
        return None


def _pickle_sem_identidade(valor) -> bytes:
    """O pickle de `valor` sem a memória de objetos repetidos (RR.12): o pickle comum grava o 2º uso de um mesmo objeto
    como referência ao 1º, e a mesma obra aberta de novo (os mesmos valores, outros objetos: um texto igual já não é o
    mesmo objeto) dava outros bytes e outra chave, e nada voltava da memória. Sem essa memória, os bytes dependem só
    dos valores, dos tipos e da ordem. Estrutura com ciclo não se converte (ValueError): recalcula."""
    import io
    f = io.BytesIO()
    p = pickle.Pickler(f, protocol=5)
    p.fast = True
    p.dump(valor)
    return f.getvalue()


def chave(nome: str, conteudo: bytes | None, *modo) -> str | None:
    """Chave da parte `nome` (PORTICO, VIGAS) do global com este conteúdo e este modo de rodada, ou None (não usar a
    memória)."""
    if conteudo is None or pasta() is None:
        return None
    from estructo.pilares.memoria_lances import impressao_do_codigo
    imp = impressao_do_codigo()
    if imp is None:
        return None
    try:
        extra = pickle.dumps((nome, modo), protocol=5)
    except Exception:                    # noqa: BLE001
        return None
    return hashlib.sha256(imp + FORMATO + extra + conteudo).hexdigest()


def arquivo(k: str, nome: str) -> Path:
    return pasta() / f"{k}.{nome}"


def arquivo_temporario(nome: str) -> str | None:
    """Um arquivo temporário vazio na pasta da memória (para o pórtico do processo ir direto para ela, sem cópia), ou
    None sem a memória."""
    p = pasta()
    if p is None:
        return None
    try:
        p.mkdir(parents=True, exist_ok=True)
        descritor, caminho = tempfile.mkstemp(prefix=f"{nome}-", suffix=".tmp", dir=p)
        os.close(descritor)
        return caminho
    except OSError:
        return None


# --- pórtico ------------------------------------------------------------------------------------------------------------

def ler_portico(k: str | None):
    """(caminho, pórtico) guardado, ou (None, None). O caminho serve para reler o pórtico (PG.55, flechas). O arquivo do
    pórtico é só o pickle (o nome é a chave): ele aparece com esse nome só pela troca de nome de um arquivo completo."""
    if k is None:
        return None, None
    caminho = arquivo(k, PORTICO)
    try:
        valor = reler_portico(str(caminho))
        os.utime(caminho)
        return str(caminho), valor
    except Exception:                    # noqa: BLE001 (ausente, truncado, ilegível: recalcula)
        return None, None


def reler_portico(caminho: str):
    """O pórtico de um arquivo da memória, de novo (PG.55: o pórtico sai da memória durante as flechas)."""
    with open(caminho, "rb") as f:
        return pickle.load(f)


def gravar_portico_do_arquivo(k: str | None, caminho_pickle: str | None) -> bool:
    """Passa à memória o arquivo com o pickle do pórtico que o processo dele gravou e que o processamento leu (PG.55):
    o da memória é ele mesmo, só com outro nome (cópia se estiver em outro disco)."""
    if k is None or not caminho_pickle or not os.path.exists(caminho_pickle):
        return False
    destino = arquivo(k, PORTICO)
    tmp = destino.with_name(f"{destino.name}.{os.getpid()}.tmp")
    try:
        destino.parent.mkdir(parents=True, exist_ok=True)
        try:
            os.replace(caminho_pickle, destino)
        except OSError:                  # outro disco: copia e troca o nome
            shutil.copyfile(caminho_pickle, tmp)
            os.replace(tmp, destino)
            os.remove(caminho_pickle)
        _aparar(destino)
        return True
    except Exception:                    # noqa: BLE001 (sem disco ou sem permissão: segue sem guardar)
        try:
            os.remove(tmp)
        except OSError:
            pass
        return False


def gravar_portico(k: str | None, portico, maximo: int = 512 * 2**20) -> bool:
    """Guarda o pórtico vivo (global sem processos) se o pickle dele voltar igual e couber em `maximo` bytes."""
    if k is None or portico is None:
        return False
    try:
        dados = _pickle_que_volta_igual(portico, maximo)
        if dados is None:
            return False
        return _gravar(arquivo(k, PORTICO), [dados])
    except Exception:                    # noqa: BLE001
        return False


# --- vigas ----------------------------------------------------------------------------------------------------------

def ler_vigas(k: str | None):
    """({planta: ProcessamentoGrelha}, {planta: erro de modelo}) guardados, ou None."""
    if k is None:
        return None
    caminho = arquivo(k, VIGAS)
    try:
        with open(caminho, "rb") as f:
            if f.read(len(FORMATO)) != FORMATO or f.readline().rstrip(b"\n") != k.encode():
                return None
            plantas, erros = pickle.load(f)
            vigas = {}
            for pid in plantas:
                guardado_pid, dados = pickle.load(f)
                if guardado_pid != pid:
                    return None
                vigas[pid] = pickle.loads(dados)
        os.utime(caminho)
        return vigas, dict(erros)
    except Exception:                    # noqa: BLE001
        return None


# RR.14 (15/12/2026, OBRA-7): o erro de uma planta que vem da conferência do modelo analítico (`solver.snapshot`,
# códigos «S<n>-…», por exemplo S2-MOLA-REGRA: mola de pilar fictício sem fórmula conferida) é resultado do modelo e
# do programa, como as vigas: com os dois iguais, ele se repete. Antes, uma planta assim impedia guardar todas, e o 2º
# global da OBRA-7 refazia 630 s de vigas. Qualquer outro erro (memória, processo, cancelamento, exceção do Python)
# continua sem guardar nada.
_CODIGO = r"S\d+-[A-Z0-9-]+: "
_ERRO_DE_MODELO = re.compile(_CODIGO + r".+", re.S)


def erros_de_modelo(erros: dict) -> bool:
    """Todos os erros das plantas são da conferência do modelo analítico: cada texto é uma lista «código: mensagem»
    separada por «; » (`_ERRO_DE_MODELO`); podem ser guardados."""
    return all(isinstance(t, str) and t and all(_ERRO_DE_MODELO.fullmatch(parte)
                                                for parte in re.split(r"; (?=" + _CODIGO + ")", t))
               for t in erros.values())


def gravar_vigas(k: str | None, vigas: dict, erros: dict | None = None) -> bool:
    """Guarda as vigas de todas as plantas, se cada uma voltar igual do pickle, com os `erros` das plantas que não
    fecharam, se forem todos de modelo (`erros_de_modelo`); senão nada."""
    erros = dict(erros or {})
    if k is None or not (vigas or erros) or not erros_de_modelo(erros):
        return False
    try:
        partes = [pickle.dumps((list(vigas), erros), protocol=5)]
        for pid, proc in vigas.items():
            dados = _pickle_que_volta_igual(proc, cabe_na_memoria=True)
            if dados is None:
                return False
            partes.append(pickle.dumps((pid, dados), protocol=5))
        return _gravar(arquivo(k, VIGAS), [FORMATO + k.encode() + b"\n", *partes])
    except Exception:                    # noqa: BLE001
        return False


# --- comum ------------------------------------------------------------------------------------------------------------

# a conferência deixa vivas até duas cópias do que volta do pickle; um objeto vivo ocupa até ~15 vezes o pickle dele
# (medido em 13/12/2026, PG.55, com os números em tuplas; as vigas não foram medidas de novo depois do PG.57)
VIVO_POR_EMPACOTADO = 15


def _cabe(empacotado: int) -> bool:
    """As duas cópias da conferência cabem na memória livre (a mesma fração dos processos de trabalho, D-560)."""
    livre = _pt.memoria_livre_mb()
    return livre is None or 2 * empacotado * VIVO_POR_EMPACOTADO / 2**20 <= livre * _pt.FRACAO_DA_MEMORIA_LIVRE


def _pickle_que_volta_igual(valor, maximo: int | None = None, cabe_na_memoria: bool = False) -> bytes | None:
    """O pickle de `valor` para guardar, ou None (não guardar; também acima de `maximo` bytes ou, com `cabe_na_memoria`,
    sem memória livre para a conferência: na OBRA-7 a máquina está no limite). A ida e volta tem de dar o mesmo objeto:
    o conteúdo do que volta igual ao do original (`_mesmo_conteudo`) e o pickle estável (o do que volta do pickle
    guardado é ele mesmo, byte a byte). Guarda-se o pickle do que voltou: o do original pode diferir só em qual texto
    igual é o mesmo objeto (o pickle lembra objetos repetidos pela identidade, e os nomes dos campos voltam
    internados), o que não muda nenhum valor."""
    dados = pickle.dumps(valor, protocol=5)
    if (maximo is not None and len(dados) > maximo) or (cabe_na_memoria and not _cabe(len(dados))):
        return None
    volta = pickle.loads(dados)
    del dados
    if not _mesmo_conteudo(volta, valor):
        return None
    guardar = pickle.dumps(volta, protocol=5)
    del volta
    return guardar if pickle.dumps(pickle.loads(guardar), protocol=5) == guardar else None


class _Resumo:
    """Arquivo só de escrita que guarda o SHA-256 do que recebe, sem os bytes."""

    def __init__(self) -> None:
        self._h = hashlib.sha256()

    def write(self, dados) -> int:
        self._h.update(dados)
        return memoryview(dados).nbytes

    def valor(self) -> bytes:
        return self._h.digest()


def _armacao_com_todas_as_marcas(armacao):
    """O pickle da armação leva só as marcas de peças que ainda existem nela; aqui entram também os números de todas.
    Os atributos vão em ordem de nome: a armação que volta do pickle recebe as marcas por último (`__setstate__`)."""
    return type(armacao), (), (sorted(armacao.__getstate__().items()), list(armacao.marcas.values()))


def _resumo_sem_identidade(valor) -> bytes:
    """O SHA-256 do `_pickle_sem_identidade`: depende só dos valores exatos, dos tipos e da ordem."""
    from estructo.vigas.armacao import ArmacaoViga
    resumo = _Resumo()
    p = pickle.Pickler(resumo, protocol=5)
    p.fast = True
    p.dispatch_table = {**copyreg.dispatch_table, ArmacaoViga: _armacao_com_todas_as_marcas}
    p.dump(valor)
    return resumo.valor()


def _mesmo_conteudo(a, b) -> bool:
    """Os dois têm os mesmos valores, tipos e ordem. PG.72 (24/12/2026): pelos bytes do pickle sem identidade; o `repr`
    das vigas da OBRA-7 escrevia cada número por extenso (~2 min na nuvem, com a trava do Python) e ainda abria os
    diagramas compactados. O que o pickle deixa de fora são só memórias de conta, que o `repr` também não mostra (as
    marcas da armação entram à parte). Bytes diferentes (matriz com outro arranjo na memória) ou estrutura com ciclo:
    decide o `repr`, a regra de antes (G3)."""
    try:
        if _resumo_sem_identidade(a) == _resumo_sem_identidade(b):
            return True
    except Exception:                    # noqa: BLE001 (ciclo: o repr decide)
        pass
    return _repr(a) == _repr(b)


def _repr(valor) -> str:
    """O `repr` sem as chaves que são id() de objeto: as marcas da armação das vigas são chaveadas pelo id() das peças e
    recriadas com os ids novos na volta do pickle (PG.8, `vigas.armacao`); o resto do texto tem de ser o mesmo."""
    return re.sub(r"\b\d{12,}: ", "", repr(valor))


def _gravar(destino: Path, partes) -> bool:
    tmp = destino.with_name(f"{destino.name}.{os.getpid()}.tmp")
    try:
        destino.parent.mkdir(parents=True, exist_ok=True)
        with open(tmp, "wb") as f:
            for p in partes:
                f.write(p)
        os.replace(tmp, destino)
        _aparar(destino)
        return True
    except Exception:                    # noqa: BLE001
        try:
            os.remove(tmp)
        except OSError:
            pass
        return False


def _aparar(recente: Path) -> None:
    """Mantém os arquivos mais recentes da pasta até `LIMITE_BYTES` (o recém-gravado sempre fica); temporários
    esquecidos com mais de um dia saem."""
    try:
        arqs = []
        for a in recente.parent.iterdir():
            st = a.stat()
            if a.suffix == ".tmp":
                if time.time() - st.st_mtime > 86400:
                    a.unlink()
                continue
            arqs.append((st.st_mtime, st.st_size, a))
    except OSError:
        return
    total = sum(t for _m, t, _a in arqs)
    for _m, t, a in sorted(arqs, key=lambda x: x[0]):
        if total <= LIMITE_BYTES:
            break
        if a == recente:
            continue
        try:
            a.unlink()
            total -= t
        except OSError:
            pass
