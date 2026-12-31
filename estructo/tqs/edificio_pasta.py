"""T.1 (pedido do Eng. Rodrigo em 22/11/2026): edifício do Estructo a partir da PASTA de um edifício do TQS. Sem Qt.

Só arquivos textuais (CLAUDE.md, nada de decifrar o EDIFICIO.DAT binário):
- `<planta>/<planta>.LDF`: geometria, dimensões e cargas da planta (lido por `estructo.tqs.ldf`, K.7a).
- `<planta>/<planta>.LST`: listagem que o Modelador Estrutural grava ao processar o LDF. Traz o edifício, a planta,
  o título da planta e a tabela «Definição de Pisos» (piso, título, cota em m, pé-direito em m, seção), que é o que
  falta ao LDF: as cotas e as repetições (D-520); e a tabela «Tipos de cargas» (nome, permanente, acidental) das
  cargas dadas por nome no LDF (D-521).
- Dados do cliente (pedido do Eng. Rodrigo em 19/12/2026): o campo «Cliente» do cabeçalho da listagem (ou, sem ela,
  a 2ª linha do título no comentário do LDF) é o nome; o CPF/CNPJ, que o TQS não tem campo próprio e o escritório
  escreve no «Título do edifício», é procurado no título e no cliente (`clientes_do_tqs`).
- `TABCAR.DAT` (binário, leitura liberada em 22/11/2026): tabela de cargas do edifício, só para completar a da
  listagem (planta sem listagem) e conferir contra ela.

Pasta de planta = subpasta da raiz com um `<nome da subpasta>.LDF` (ESPACIAL, VIGAS, PILAR... não têm). Sem a
listagem, a planta entra com cota e altura desconhecidas e a janela de importação as pede.

Correspondência TQS → Estructo (D-520):
- TQS: cada piso tem cota e pé-direito (altura ATÉ ele, a partir do piso de baixo); planta com vários pisos = repetida.
- Estructo: pavimento com cota do primeiro piso, `altura` até o pavimento de cima e `repeticoes` = número de pisos.
  A altura sai da cota da planta seguinte: (cota seguinte − cota) / repetições, conferida contra os pés-direitos.
- Planta mais alta: não há piso acima; altura = o pé-direito dela (hipótese, com aviso).
- Tipo do pavimento: pelo nome da planta e, se não der, pelo título; planta repetida sem nome reconhecido = «Tipo»;
  a mais baixa é a Fundação (o Estructo exige uma, D-276).
"""
from __future__ import annotations

import re
import unicodedata
from dataclasses import dataclass, field
from pathlib import Path

from estructo.modelo import TIPOS_PAVIMENTO
from estructo.tqs import texto_de_bytes
from estructo.tqs.criterios_pasta import CriteriosModeloPasta, FckPasta, ler_criterios_modelo, ler_fck

TOL = 1e-3      # m

_NUM = r"-?(?:\d+\.?\d*|\.\d+)"
# A coluna Seção é um inteiro isolado (seguido de espaço ou fim): com só «\b», no título «TIPO 1» o «1» virava a cota e
# o «3» de «3.42» passava por Seção (OBRA-4, 06/12/2026; ver test_listagem_titulo_do_piso_com_espaco_e_numero).
_LINHA_PISO = re.compile(rf"^\s*(\d+)\s+(?:(.*?)\s+)?({_NUM})\s+({_NUM})\s+\d+(?=\s|$)")
_LINHA_TIPO = re.compile(rf"^(\S+)\s+({_NUM})\s+({_NUM})\s+tf/m[23]?\b")
_CAMPO = re.compile(r"^(Edifício|Planta|Título geral|Cliente|Título planta)\s*\.+\s*(.*?)\s*$")
# comentário do LDF: «$     Edifício  <nome>  Projeto 1» e, nas duas linhas seguintes, o título geral e o cliente
_LDF_EDIFICIO = re.compile(r"^\$\s*Edif\S*\s+\S.*\bProjeto\s+\d+\s*$")

# nome normalizado (sem acento, minúsculo) → tipo do pavimento; a primeira palavra-chave que aparece vence
_PALAVRAS_TIPO = (
    ("fund", "Fundação"), ("baldrame", "Fundação"), ("-fun", "Fundação"), ("subsolo", "Subsolo"), ("garag", "Garagem"),
    ("terreo", "Térreo"), ("sobressolo", "Sobressolo"), ("mezanino", "Mezanino"), ("primeiro", "Primeiro"),
    ("tipo", "Tipo"), ("penthouse", "Penthouse"), ("duplex", "Penthouse"), ("atico", "Ático"),
    ("barrilete", "Barrilete"), ("maquina", "Casa de Máquinas"), ("reserv", "Reservatório"),
    ("caixa", "Reservatório"), ("cobert", "Cobertura"), ("telhado", "Cobertura"),
)


@dataclass(frozen=True)
class PisoTQS:
    numero: int
    titulo: str
    cota: float           # m
    pe_direito: float     # m, do piso de baixo até este


@dataclass(frozen=True)
class ListagemPlanta:
    """O que a listagem `<planta>.LST` diz da planta (o cabeçalho do licenciado, no alto da página, não é guardado)."""
    edificio: str = ""
    planta: str = ""
    titulo_geral: str = ""
    titulo_planta: str = ""
    pisos: tuple[PisoTQS, ...] = ()
    # D-521: tabela «Tipos de cargas» do caso 1 (nome → permanente, acidental, na unidade do TQS) das cargas usadas
    tipos_cargas: tuple[tuple[str, float, float], ...] = ()
    cliente: str = ""       # campo «Cliente» dos Dados do edifício do TQS


@dataclass
class PlantaPasta:
    nome: str                       # nome da planta no TQS (= subpasta)
    ldf: Path
    listagem: ListagemPlanta | None
    tipo: str = "Outro"
    cota: float | None = None       # m
    altura: float | None = None     # m, até a planta de cima
    repeticoes: int = 1

    @property
    def titulo(self) -> str:
        return self.listagem.titulo_planta if self.listagem else ""

    @property
    def pisos(self) -> tuple[PisoTQS, ...]:
        return self.listagem.pisos if self.listagem else ()


@dataclass
class EdificioPasta:
    pasta: Path
    nome: str
    titulo: str
    plantas: list[PlantaPasta] = field(default_factory=list)
    avisos: list[str] = field(default_factory=list)
    # T.5N2 (pedido de 23/11/2026): ler também a armadura das vigas dos desenhos DWG do TQS (pasta VIGAS da planta)
    armaduras: bool = True
    # T.10o: fck do edifício pelos critérios em texto da raiz (CRITESC/GRELHANL/CRESCRIT, SELEC, FUNDAC); sem a API
    fck: FckPasta | None = None
    # C3 (D-1660): critérios do modelo da ligação viga–pilar (CRITPOR/CRITGRE), que `criterios_do_tqs` leva ao projeto
    criterios_modelo: CriteriosModeloPasta | None = None
    cliente: str = ""       # campo «Cliente» dos Dados do edifício do TQS (o CPF/CNPJ costuma estar no `titulo`)


def _normal(texto: str) -> str:
    return "".join(c for c in unicodedata.normalize("NFD", texto or "") if unicodedata.category(c) != "Mn").lower()


def ler_listagem_planta(conteudo: bytes | str) -> ListagemPlanta:
    """Cabeçalho «Planta lida do edifício» e a tabela «Definição de Pisos» da listagem do LDF."""
    campos: dict[str, str] = {}
    pisos: list[PisoTQS] = []
    tipos: dict[str, tuple[float, float]] = {}
    estado = ""          # "" → "tabela" (depois do título) → "linhas" (depois da primeira linha de piso)
    em_tipos = False
    for linha in texto_de_bytes(conteudo).split("\n"):
        if linha.startswith("Tipos de cargas"):
            em_tipos = not tipos          # a primeira tabela basta (as dos outros casos repetem os valores)
            continue
        if em_tipos:
            if linha.startswith("Cargas definidas"):
                em_tipos = False
            elif (m := _LINHA_TIPO.match(linha)) and m.group(1) != "Nome":
                tipos.setdefault(m.group(1), (float(m.group(2)), float(m.group(3))))
            continue
        if "Definição de Pisos" in linha:
            estado = "tabela"
            continue
        if estado in ("tabela", "linhas"):
            m = _LINHA_PISO.match(linha)
            if m:
                pisos.append(PisoTQS(int(m.group(1)), (m.group(2) or "").strip(), float(m.group(3)),
                                     float(m.group(4))))
                estado = "linhas"
            elif estado == "linhas" and not linha.strip():
                estado = "fim"
            continue
        if estado == "":
            m = _CAMPO.match(linha.strip())
            if m and m.group(1) not in campos:
                campos[m.group(1)] = m.group(2)
    return ListagemPlanta(campos.get("Edifício", ""), campos.get("Planta", ""), campos.get("Título geral", ""),
                          campos.get("Título planta", ""), tuple(pisos),
                          tuple((n, a, b) for n, (a, b) in tipos.items()), campos.get("Cliente", ""))


def ler_cabecalho_ldf(conteudo: bytes | str) -> tuple[str, str]:
    """(título geral, cliente) do comentário que o Modelador grava no alto do LDF: as duas linhas depois de
    «$ Edifício <nome> Projeto 1». Para a planta sem listagem; vazio se o cabeçalho não está lá."""
    linhas = texto_de_bytes(conteudo).split("\n")[:30]
    for i, linha in enumerate(linhas):
        if _LDF_EDIFICIO.match(linha.strip()):
            seguintes = [x.strip() for x in linhas[i + 1:i + 3]]
            if len(seguintes) == 2 and all(x.startswith("$") for x in seguintes):
                return seguintes[0][1:].strip(), seguintes[1][1:].strip()
            break
    return "", ""


# CPF 000.000.000-00 e CNPJ 00.000.000/0000-00, com ou sem a pontuação; o número cru só vale com o dígito verificador
# certo (um número qualquer de 11 ou 14 dígitos no título não vira documento)
_DOC_PONTUADO = re.compile(r"(?<![\d./-])(\d{3}\.\d{3}\.\d{3}-\d{2}|\d{2}\.\d{3}\.\d{3}/\d{4}-\d{2})(?![\d./-])")
_DOC_CRU = re.compile(r"(?<![\d./-])(\d{11}|\d{14})(?![\d./-])")
_ROTULO_DOC = re.compile(r"\b(CPF|CNPJ|CPF/CNPJ)\b\s*(n[º°o.]*)?\s*[:\-–]?\s*$", re.IGNORECASE)


def documento_no_texto(texto: str) -> tuple[str, str]:
    """(CPF/CNPJ achado, o texto sem ele e sem o rótulo «CPF:»/«CNPJ»); ("", texto) se não há."""
    from estructo.modelo.obra import cnpj_valido, cpf_valido
    m = _DOC_PONTUADO.search(texto)
    if m is None:
        m = next((c for c in _DOC_CRU.finditer(texto)
                  if (cpf_valido if len(c.group(1)) == 11 else cnpj_valido)(c.group(1))), None)
    if m is None:
        return "", texto.strip()
    antes = _ROTULO_DOC.sub("", texto[:m.start()])
    resto = f"{antes} {texto[m.end():]}"
    resto = re.sub(r"\s+", " ", resto).strip(" -–|,;:/()")
    return m.group(1), resto.strip()


def clientes_do_tqs(ed: EdificioPasta) -> tuple[list[str], list[str]]:
    """(clientes «Nome | CPF/CNPJ» para a obra, avisos) pelo que o TQS guarda nos Dados do edifício (pedido do Eng.
    Rodrigo em 19/12/2026). O TQS não tem campo de CPF/CNPJ: o escritório o escreve no «Título do edifício»; ele é
    procurado no título e, se não estiver lá, no próprio «Cliente». O nome é o «Cliente» (sem o documento); sem ele, o
    que sobra do título."""
    from estructo.modelo.obra import formatar_documento, juntar, problema_documento
    doc, nome = documento_no_texto(ed.cliente)
    doc_titulo, resto_titulo = documento_no_texto(ed.titulo)
    doc = doc_titulo or doc
    if not nome and doc_titulo:
        nome = resto_titulo
    if not nome and not doc:
        return [], []
    avisos = []
    if doc:
        doc = formatar_documento(doc)
        if problema := problema_documento(doc):
            avisos.append(f"cliente do TQS: {problema} ({doc}); confira nos Dados do projeto")
    if not ed.cliente.strip():
        avisos.append("cliente do TQS sem nome no campo «Cliente»: o nome veio do título do edifício; confira nos "
                      "Dados do projeto")
    cliente = juntar(nome, doc)
    avisos.insert(0, f"cliente lido do TQS: {cliente}")
    return [cliente], avisos


def tipo_da_planta(nome: str, titulo: str = "", repeticoes: int = 1) -> str:
    """Tipo do pavimento (um de TIPOS_PAVIMENTO) pelo nome da planta e, se não der, pelo título."""
    for texto in (nome, titulo):
        n = _normal(texto)
        for chave, tipo in _PALAVRAS_TIPO:
            if chave in n:
                return tipo
    return "Tipo" if repeticoes > 1 else "Outro"


def _arquivo(pasta: Path, nome: str, extensao: str) -> Path | None:
    alvo = f"{nome}.{extensao}".lower()
    return next((f for f in pasta.iterdir() if f.is_file() and f.name.lower() == alvo), None)


def deduzir_niveis(plantas: list[PlantaPasta]) -> list[str]:
    """Cota, altura, repetições e tipo de cada planta pelos pisos das listagens; devolve os avisos. Plantas com
    pisos ficam em ordem de piso; as sem listagem vão para o fim, com cota e altura desconhecidas."""
    avisos: list[str] = []
    com = sorted((p for p in plantas if p.pisos), key=lambda p: p.pisos[0].numero)
    sem = [p for p in plantas if not p.pisos]
    plantas[:] = com + sem
    for p in sem:
        avisos.append(f"{p.nome}: sem a listagem {p.nome}.LST com a definição de pisos; informe cota, altura e "
                      "repetições (processe a planta no TQS para gravá-la)")
    vistos: dict[int, str] = {}
    for p in com:
        numeros = [s.numero for s in p.pisos]
        if numeros != list(range(numeros[0], numeros[0] + len(numeros))):
            avisos.append(f"{p.nome}: pisos {numeros} não são consecutivos")
        for n in numeros:
            if n in vistos:
                avisos.append(f"{p.nome}: piso {n} também está na planta {vistos[n]}")
            vistos[n] = p.nome
        p.cota, p.repeticoes = p.pisos[0].cota, len(p.pisos)
    for k, p in enumerate(com):
        cima = com[k + 1] if k + 1 < len(com) else None
        # pés-direitos dos pisos acima do primeiro desta planta, até o primeiro da de cima (inclusive)
        pds = [s.pe_direito for s in p.pisos[1:]] + ([cima.pisos[0].pe_direito] if cima else [])
        if cima is not None:
            p.altura = (cima.cota - p.cota) / p.repeticoes
            if p.altura <= TOL:
                avisos.append(f"{p.nome}: cota {p.cota:.2f} m não fica abaixo da de {cima.nome} ({cima.cota:.2f} m)")
            elif any(abs(pd - p.altura) > TOL for pd in pds if pd > TOL):
                avisos.append(f"{p.nome}: pés-direitos {sorted(set(pds))} diferentes entre as repetições; adotada a "
                              f"altura média {p.altura:.3f} m (confira)")
        else:
            p.altura = p.pisos[-1].pe_direito if p.pisos[-1].pe_direito > TOL else 3.0
            avisos.append(f"{p.nome}: planta mais alta, sem piso acima; altura = pé-direito dela, {p.altura:.2f} m "
                          "(hipótese, D-520)")
    for p in plantas:
        p.tipo = tipo_da_planta(p.nome, p.titulo, p.repeticoes)
    fundacoes = [p for p in plantas if p.tipo == "Fundação"]
    if com and (not fundacoes or fundacoes[0] is not com[0]):
        for p in fundacoes:
            p.tipo = "Outro"
        com[0].tipo = "Fundação"
        avisos.append(f"{com[0].nome}: é a planta mais baixa e virou a Fundação do Estructo (D-276)")
    for p in fundacoes[1:]:
        if p.tipo == "Fundação":
            p.tipo = "Outro"
            avisos.append(f"{p.nome}: só pode haver uma Fundação; tipo «Outro»")
    return avisos


def ler_pasta(pasta: str | Path) -> EdificioPasta:
    """Plantas da pasta do edifício do TQS (raiz com uma subpasta por planta). Só lê; nunca grava na pasta."""
    raiz = Path(pasta)
    if not raiz.is_dir():
        raise ValueError(f"pasta não encontrada: {raiz}")
    plantas: list[PlantaPasta] = []
    for sub in sorted((d for d in raiz.iterdir() if d.is_dir()), key=lambda d: d.name.lower()):
        ldf = _arquivo(sub, sub.name, "ldf")
        if ldf is None:
            continue
        lst = _arquivo(sub, sub.name, "lst")
        listagem = ler_listagem_planta(lst.read_bytes()) if lst is not None else None
        plantas.append(PlantaPasta(sub.name, ldf, listagem))
    if not plantas:
        raise ValueError(f"{raiz}: nenhuma planta do TQS (subpasta com <planta>.LDF)")
    nome = next((p.listagem.edificio for p in plantas if p.listagem and p.listagem.edificio), "") or raiz.name
    titulo = next((p.listagem.titulo_geral for p in plantas if p.listagem and p.listagem.titulo_geral), "")
    cliente = next((p.listagem.cliente for p in plantas if p.listagem and p.listagem.cliente), "")
    if not titulo or not cliente:          # planta sem listagem: o comentário do LDF traz os dois
        for p in plantas:
            with open(p.ldf, "rb") as f:
                t, c = ler_cabecalho_ldf(f.read(4096))
            titulo, cliente = titulo or t, cliente or c
            if titulo and cliente:
                break
    ed = EdificioPasta(raiz, nome, titulo, plantas, cliente=cliente)
    ed.avisos = deduzir_niveis(ed.plantas)
    ed.fck = ler_fck(raiz)
    if ed.fck.vigas_lajes is not None:
        ed.avisos.append(f"fck de vigas e lajes C{ed.fck.vigas_lajes:g} lido do {ed.fck.origem_vigas_lajes}")
    ed.avisos += ed.fck.avisos
    ed.criterios_modelo = ler_criterios_modelo(raiz)
    ed.avisos += ed.criterios_modelo.avisos
    from estructo.criterios import POR_CHAVE
    fora = [f"{POR_CHAVE[k].rotulo} = {v if isinstance(v, str) else format(v, 'g')} ({arq})"
            for k, (v, arq) in ed.criterios_modelo.valores.items()
            if (v != POR_CHAVE[k].padrao if isinstance(v, str) else abs(v - float(POR_CHAVE[k].padrao)) > 1e-9)]
    if fora:
        ed.avisos.append("critérios do modelo do TQS diferentes do padrão do Estructo, usados na obra importada: "
                         + "; ".join(fora))
    return ed


ELS_FATOR_MODULO_TQS = 1.1          # D-2603: «Secante+10%» também no pórtico de serviço


def criterios_do_tqs(ed: EdificioPasta, edificio, data: str = "") -> list:
    """C3 (D-1660): as sobrescritas de escopo «edifício» com os critérios do modelo lidos da pasta do TQS
    (`ler_criterios_modelo`), para a obra importada calcular com a mesma ligação viga–pilar que o TQS usou. Quem cria o
    projeto as põe em `projeto.criterios` antes de `adicionar_edificio` (que só copia do escritório o que o edifício
    ainda não tem)."""
    from estructo.modelo import Criterio
    lidos = ed.criterios_modelo or CriteriosModeloPasta()
    saida = [Criterio(chave, valor, "edifício", edificio.id, f"TQS: {arquivo}", data)
             for chave, (valor, arquivo) in lidos.valores.items()]
    # VI.11c (D-2235): ψ da acidental e γg favorável do CARRPOR.DAT (combinações do pórtico do TQS)
    from estructo.tqs.carrpor import criterios_do_carrpor
    ja = {c.chave for c in saida}
    saida += [Criterio(k, v, "edifício", edificio.id, "TQS: ESPACIAL/CARRPOR.DAT", data)
              for k, v in criterios_do_carrpor(ed.pasta).items() if k not in ja]
    # D-2603: o pórtico de serviço do TQS (PORTELS.POR) usa 1,1·Ecs no deslocamento do vento; o padrão do Estructo é o Ecs
    saida.append(Criterio("els_fator_modulo", ELS_FATOR_MODULO_TQS, "edifício", edificio.id,
                          "TQS: Secante+10% no pórtico de serviço (D-2603)", data))
    # D-3919: no LDF as vigas que se ligam têm o mesmo nó; pontas a poucos centímetros uma da outra («B», balanço) ficam soltas
    saida.append(Criterio("vigas_canto_desenhado_liga", 0.0, "edifício", edificio.id, "TQS: LDF das plantas (D-3919)", data))
    # D-2537: sem P-Δ o TQS majora os horizontais por MultH = 0,95·FAVt também acima de 1,3
    from estructo.tqs.comparar_estabilidade import multh_nas_combinacoes
    espacial = Path(ed.pasta) / "ESPACIAL"
    poralf = _arquivo(espacial, "PORALF", "lst") if espacial.is_dir() else None
    if poralf is not None and multh_nas_combinacoes(poralf.read_bytes()):
        saida.append(Criterio("p_delta_aplicar", "0,95·γz sem limite", "edifício", edificio.id,
                              "TQS: ESPACIAL/PORALF.LST", data))
    # D-2590: o TQS arma o bloco baixo para a carga com o aviso do ângulo da biela, em vez de recusar
    if any(pav.blocos for pav in getattr(edificio, "pavimentos", ())):
        saida.append(Criterio("blocos_bielas_rasas", True, "edifício", edificio.id, "TQS: bloco armado com aviso", data))
    # D-2668 e D-2669: a leitura do momento na largura da RPU e a acomodação da ancoragem que o TQS usou na obra
    if any(getattr(pav, "rpus", None) for pav in getattr(edificio, "pavimentos", ())):
        from estructo.tqs.importar_rpus import criterios_das_rpus
        saida += criterios_das_rpus(ed, edificio)
    return saida


def _fck_das_plantas(ed: EdificioPasta, edificio, aplicar: bool) -> list[str]:
    """T.10o2: plantas cujas vigas o TQS dimensionou com outro fck que o do edifício (listagem de antes da mudança do
    fck nos Materiais). Com `aplicar`, `Pavimento.fck` da planta = o da listagem; sem, só o aviso."""
    from estructo.tqs.criterios_pasta import TOL_MPA, fck_vigas_das_plantas
    avisos = []
    por_planta = fck_vigas_das_plantas(ed.pasta)
    for pav in edificio.pavimentos:
        lido = por_planta.get(pav.nome)
        if lido is None or abs(lido[0] - edificio.fck_do_pavimento(pav)) <= TOL_MPA:
            continue
        if aplicar:
            pav.fck = lido[0]
            avisos.append(f"{pav.nome}: vigas e lajes em C{lido[0]:g}, como o TQS dimensionou ({lido[1]}); o edifício "
                          f"está em C{edificio.fck:g}")
        else:
            avisos.append(f"{pav.nome}: o TQS dimensionou as vigas em C{lido[0]:g} ({lido[1]}) e o edifício está em "
                          f"C{edificio.fck:g}: a planta não foi reprocessada no TQS depois da mudança do fck")
    return avisos


def _fck_dos_pilares_das_plantas(ed: EdificioPasta, edificio) -> list[str]:
    """D-3687 (VI.11g7): o fck dos pilares por planta, da coluna «fck» do PILAR/SELEC.LST (no TQS o concreto dos pilares varia por
    piso). Cada lance da listagem, de baixo para cima, é a ocorrência de planta a que ele chega, como em
    `Pavimento.fck_pilares`. Fica no edifício o menor fck (`ler_fck`); a planta com outro ganha o seu. Pilar com outro
    número de lances que o do Estructo fica de fora; ocorrências da mesma planta com fck diferentes: o menor, com aviso."""
    from estructo.tqs import resultados_pilares as rp
    from estructo.tqs.criterios_pasta import TOL_MPA
    pasta = Path(ed.pasta) / "PILAR" / "SELEC.LST"
    if not pasta.is_file():
        return []
    selec = rp.ler_selec(rp.ler_texto(pasta))
    pisos = edificio.instancias()
    lidos: dict[str, set[float]] = {}
    for p in edificio.pilares:
        ids = [i.pavimento_id for i in pisos]
        if p.nasce_pavimento_id not in ids or p.morre_pavimento_id not in ids:
            continue
        nasce = ids.index(p.nasce_pavimento_id)
        morre = len(ids) - 1 - ids[::-1].index(p.morre_pavimento_id)
        lances = sorted(selec.get(p.nome, ()), key=lambda la: la.numero)
        if len(lances) != morre - nasce:
            continue
        for pav_id, la in zip(ids[nasce + 1:morre + 1], lances):
            if la.fck_mpa:
                lidos.setdefault(pav_id, set()).add(float(la.fck_mpa))
    avisos = []
    for pav in edificio.pavimentos:
        fcks = sorted(lidos.get(pav.id, ()))
        if not fcks:
            continue
        if fcks[-1] - fcks[0] > TOL_MPA:
            avisos.append(f"{pav.nome}: pilares com fck {', '.join(f'C{v:g}' for v in fcks)} no SELEC.LST; fica C{fcks[0]:g}, "
                          "o menor (D-3687)")
        if abs(fcks[0] - edificio.fck_do_pavimento(pav, pilares=True)) > TOL_MPA:
            pav.fck_pilares = fcks[0]
    return avisos


def fck_dos_protendidos_do_tqs(edificio, avisos: list[str] | None = None) -> None:
    """OBRA-3 R02 (09/12/2026): o TQS não tem classe de concreto própria para os protendidos; a viga protendida
    (LDF «PROTENDIDA», D-1338) é calculada com o fck das vigas e lajes (VIGAS/ESTRIB.LST da Superior: «FCK = 400
    KGF/CM2», a entrega 016 diz C40). Com alguma viga protendida importada, `Edificio.fck_protendidos` (D-530, que vai
    nas notas da folha das vigas protendidas) fica com o fck das vigas e lajes, não com o padrão do Estructo."""
    from estructo.modelo.elementos import viga_protendida
    # T.10o2: o fck das vigas da PLANTA onde está a protendida (o TQS dimensiona por planta; OBRA-3: C40 no 02-SUPERIOR
    # e C30 nas outras); em plantas com fck diferentes, o maior, com aviso
    fcks = sorted({float(p.fck if p.fck is not None else edificio.fck)
                   for p in edificio.pavimentos if any(viga_protendida(v) for v in p.vigas)})
    if fcks:
        edificio.fck_vigas_protendidas = fcks[-1]
        if len(fcks) > 1 and avisos is not None:
            avisos.append(f"vigas protendidas em plantas com fck {', '.join(f'C{v:g}' for v in fcks)}; a classe das "
                          f"vigas protendidas fica C{fcks[-1]:g} (a maior)")


_COBR_SAPATA = re.compile(r"^\s*Cobrimento \(cm\)\s*=\s*([\d.]+)", re.M)


def cobrimentos_dos_pilares_e_sapatas(ed: EdificioPasta, edificio) -> list[str]:
    """D-3687 (VI.11g7): o cobrimento com que o TQS dimensionou, nas pastas sem a API: o dos pilares da coluna «Cobr» do
    PILAR/SELEC.LST (o maior dos lances) e o das sapatas do «Cobrimento (cm)» da FUNDAC/DIMSAP.LST. Só o que difere do
    cobrimento que o elemento já teria no Estructo (Tabela 7.2 pela CAA) vai para o elemento."""
    from estructo.fundacoes.sapatas.calculo import materiais
    from estructo.pilares.dimensionamento import cobrimento_do_pilar
    from estructo.tqs import resultados_pilares as rp
    avisos: list[str] = []
    selec = Path(ed.pasta) / "PILAR" / "SELEC.LST"
    if selec.is_file():
        lidos = {nome: {la.cobrimento_cm for la in lances if la.cobrimento_cm} for nome, lances in rp.ler_selec(rp.ler_texto(selec)).items()}
        mudou = set()
        for p in edificio.pilares:
            cobs = lidos.get(p.nome)
            if cobs and abs(max(cobs) / 100.0 - cobrimento_do_pilar(edificio, p)) > 1e-6:
                p.cobrimento = round(max(cobs) / 100.0, 6)
                mudou.add(max(cobs))
        if mudou:
            avisos.append(f"pilares com cobrimento de {', '.join(f'{c:g}' for c in sorted(mudou))} cm, lido do SELEC.LST (D-3687)")
    dimsap = Path(ed.pasta) / "FUNDAC" / "DIMSAP.LST"
    m = _COBR_SAPATA.search(rp.ler_texto(dimsap)) if dimsap.is_file() else None
    if m and float(m.group(1)) > 0:
        cob = round(float(m.group(1)) / 100.0, 6)
        mudou = [s for pav in edificio.pavimentos for s in pav.sapatas if abs(cob - materiais(edificio, s)[1]) > 1e-6]
        for s in mudou:
            s.cobrimento = cob
        if mudou:
            avisos.append(f"sapatas com cobrimento de {cob * 100:g} cm, lido da DIMSAP.LST (D-3687)")
    return avisos


def cobrimentos_das_vigas(ed: EdificioPasta, edificio, plantas) -> list[str]:
    """VI.10 (06/12/2026): o cobrimento de cada viga do TQS vai para `Viga.cobrimento` (m). Sem ele, a viga ficava com
    o cobrimento do Estructo pela CAA, e nas de 14 cm a torção caía em bw − 2·c1 < A/u (NBR 6118:2023 17.5.1.4.1) e o
    d de flexão e cisalhamento mudava. Fontes, na ordem (D-1214):
    1. «Cob/S=2.0 0.0 CM» do `VIGAS/RELGER.LST` da planta (a última rodada do CAD/Vigas);
    2. «-COBR.= 2.0 CM» do `VIGAS/ESTRIB.LST`, que sai completo: o RELGER pode guardar só a última rodada e não listar
       a viga (achado C10 da VI.10b8: 02-SUPERIOR/02-COBERTURA das obras reais com 1 a 3 vigas no RELGER);
    3. sem os dois, o cobrimento de vigas dos critérios do edifício (`beamCover` do volta.json), em `volta._cobrimentos`.
    Os dois arquivos nomeiam a viga pelo título do LDF («VP201» = V901). O cobrimento superior adicional («Cob/S»
    2º número, «COBR.SUPER.DIFER.») o Estructo não tem: fica o cobrimento, com aviso quando não é zero."""
    from estructo.tqs.resultados_vigas import ler_estrib_cobrimentos, ler_relger
    avisos = []
    for p, pt in zip(ed.plantas, plantas):
        pav = next((x for x in edificio.pavimentos if x.nome == p.nome), None)
        if pav is None or p.ldf is None:
            continue
        cobs: dict[str, float] = {}
        adicionais: dict[str, float] = {}
        estrib = _arquivo(p.ldf.parent / "VIGAS", "ESTRIB", "lst") if (p.ldf.parent / "VIGAS").is_dir() else None
        if estrib is not None:
            try:
                for nome_tqs, c in ler_estrib_cobrimentos(estrib.read_bytes()).items():
                    if c.cobrimento > 0:
                        cobs[nome_tqs] = c.cobrimento
                        adicionais[nome_tqs] = c.superior_adicional
            except (OSError, ValueError) as erro:
                avisos.append(f"{p.nome}: ESTRIB.LST não lido ({erro})")
        relger = _arquivo(p.ldf.parent / "VIGAS", "RELGER", "lst") if (p.ldf.parent / "VIGAS").is_dir() else None
        if relger is not None:
            try:
                for nome_tqs, vr in ler_relger(relger.read_bytes()).vigas.items():
                    if vr.cobrimento is not None and vr.cobrimento > 0:
                        cobs[nome_tqs] = vr.cobrimento        # o RELGER (rodada mais recente) vale sobre o ESTRIB
            except (OSError, ValueError) as erro:
                avisos.append(f"{p.nome}: RELGER.LST não lido ({erro}); fica o cobrimento do ESTRIB.LST ou o do "
                              "edifício")
        if not cobs:
            continue
        nome_do_titulo = {v.titulo: v.nome for v in pt.planta.vigas if v.titulo}
        por_nome = {v.nome: v for v in pav.vigas}
        for nome_tqs, cob in cobs.items():
            viga = por_nome.get(nome_do_titulo.get(nome_tqs, nome_tqs))
            if viga is None:
                continue
            viga.cobrimento = round(cob / 100.0, 6)
            if adicionais.get(nome_tqs, 0.0) > 0:
                avisos.append(f"{p.nome}: {viga.nome} com cobrimento superior adicional de "
                              f"{adicionais[nome_tqs]:g} cm no TQS; o Estructo usa {cob:g} cm nas duas faces")
    return avisos


def casos_proprios_da_pasta(pasta) -> dict:
    """D-3782: {número do caso no LDF: `CasoCarga`} dos casos de carga próprios do edifício, pelo ESPACIAL/CARRPOR.DAT."""
    from estructo.modelo import CasoCarga
    from estructo.tqs.carrpor import casos_proprios
    arq = Path(pasta) / "ESPACIAL" / "CARRPOR.DAT"
    if not arq.is_file():
        return {}
    return {n: CasoCarga(titulo, natureza, "lido do TQS", psi=psi)
            for n, (titulo, natureza, psi) in casos_proprios(arq.read_bytes()).items()}


def importar(ed: EdificioPasta, fck: float, nome: str | None = None, fator_tf_kn: float | None = None,
             volta: dict | None = None, semente_ids: str | None = None, fck_vigas_por_planta: bool = True):
    """Edifício do Estructo pelas plantas (com cota, altura, repetições e tipo já conferidos na janela) e a lista
    de avisos (os da pasta e os da montagem pelo LDF). PB.3: os critérios lidos pela API do TQS (`volta`, ou o
    `volta.json` que o `ler_do_tqs.py` gravou para esta pasta, `estructo.tqs.volta`) completam o que o LDF não traz.
    `semente_ids` (VI.10b5, achado C9): os ids dos objetos saem da sequência reproduzível dessa semente
    (`modelo.ids.ids_reproduziveis`), e a mesma pasta importada de novo dá o mesmo edifício, id por id; sem ela, ids
    aleatórios, como na importação pela tela.
    `fck_vigas_por_planta` (T.10o2, D-1215 DECIDIDA pelo Eng. Rodrigo em 09/12/2026, «fck da listagem de cada planta»,
    também na importação pela tela): cada planta fica com o fck com que o TQS dimensionou as vigas dela (ESTRIB/RELGER),
    quando difere do edifício; com False, o fck do edifício vale em todas e essas plantas só avisam."""
    if semente_ids is not None:
        from estructo.modelo.ids import ids_reproduziveis
        with ids_reproduziveis(semente_ids):
            return importar(ed, fck, nome, fator_tf_kn, volta, fck_vigas_por_planta=fck_vigas_por_planta)
    from estructo.tqs.importar_ldf import PlantaTQS, edificio_de_ldf
    from estructo.tqs.ldf import ler_ldf
    from estructo.unidades import KN_POR_TF
    fator = KN_POR_TF if fator_tf_kn is None else fator_tf_kn
    faltam = [p.nome for p in ed.plantas if p.cota is None or p.altura is None]
    if faltam:
        raise ValueError(f"informe cota e altura de: {', '.join(faltam)}")
    tipos_invalidos = [p.nome for p in ed.plantas if p.tipo not in TIPOS_PAVIMENTO]
    if tipos_invalidos:
        raise ValueError(f"tipo de pavimento inválido em: {', '.join(tipos_invalidos)}")
    tabcar, avisos_tabela = ler_tabela_cargas(ed.pasta)
    pisos_aux, avisos_pax = pisos_auxiliares_da_pasta(ed.pasta)
    avisos_tabela += avisos_pax
    casos = casos_proprios_da_pasta(ed.pasta)                   # D-3782
    plantas = []
    for p in ed.plantas:
        # D-521: a tabela da listagem da planta (texto) vale; o TABCAR.DAT (binário) completa e é conferido contra ela
        tabela = dict(tabcar or {})
        for nome_carga, perm, acid in (p.listagem.tipos_cargas if p.listagem else ()):
            antes = tabela.get(nome_carga)
            if antes is not None and (abs(antes[0] - perm) > 5e-4 or abs(antes[1] - acid) > 5e-4):
                avisos_tabela.append(f"{p.nome}: carga {nome_carga} na listagem {perm:g}/{acid:g} ≠ TABCAR.DAT "
                                     f"{antes[0]:g}/{antes[1]:g}; vale a da listagem")
            tabela[nome_carga] = (perm, acid)
        plantas.append(PlantaTQS(p.nome, p.tipo, float(p.cota), float(p.altura),
                                 ler_ldf(p.ldf.read_bytes(), fator, tabela or None, tolerante=True),
                                 int(p.repeticoes), casos_proprios=casos))
        # D-2017: desnível dos PAX desta planta lido do MODELPAVX.DAT (a dedução da D-112 só sem ele)
        if lista := pisos_aux.get(p.nome.upper()):
            plantas[-1].niveis_auxiliares = {k: v for k, v in enumerate(lista) if k > 0}
    edificio, avisos = edificio_de_ldf(nome or ed.nome, plantas, fck)
    # T.10o: pilares e fundações com o fck que a pasta do TQS traz em texto (vigas e lajes: o `fck` da chamada, que a
    # janela preenche com o lido da raiz); a API (volta.json), quando houver, vale por cima
    if ed.fck is not None:
        if ed.fck.pilares is not None:
            edificio.fck_pilares = ed.fck.pilares
        if ed.fck.fundacoes is not None:
            edificio.fck_fundacoes = ed.fck.fundacoes
        if ed.fck.vigas_lajes is not None and abs(ed.fck.vigas_lajes - fck) > 0.05:
            avisos.append(f"fck de vigas e lajes C{fck:g} na importação × C{ed.fck.vigas_lajes:g} no "
                          f"{ed.fck.origem_vigas_lajes} do TQS; vale o escolhido na importação")
    avisos += _fck_das_plantas(ed, edificio, fck_vigas_por_planta)
    avisos += _fck_dos_pilares_das_plantas(ed, edificio)
    fck_dos_protendidos_do_tqs(edificio, avisos)
    avisos += cobrimentos_das_vigas(ed, edificio, plantas)
    avisos += cobrimentos_dos_pilares_e_sapatas(ed, edificio)
    avisos += modelo_do_porfor(ed.pasta, edificio)              # VI.2b (ADR-0016)
    from estructo.tqs.carrpor import vento_do_carrpor
    avisos += vento_do_carrpor(ed.pasta, edificio)              # D-1710: o vento do TQS sem a API (a API substitui)
    # T.10f (OBRA-1): o número da fundação no TQS («P8020» → 20), para achar o bloco na FUNDAC quando o título do LDF
    # é outro («0003» × «B20/B21/B25/B26» no NOMBLOF.DAT)
    numeros = {}
    for pt in plantas:
        for q in pt.planta.pilares:
            if q.fundacao and re.fullmatch(r"P8\d{3}", q.nome or ""):
                numeros.setdefault(q.titulo or q.nome, int(q.nome[1:]) - 8000)
    from estructo.tqs import volta as vt
    if volta is None:
        datas = [p.ldf.stat().st_mtime for p in ed.plantas if p.ldf is not None and p.ldf.is_file()]
        volta = vt.ler(Path(ed.pasta).name, mais_novo_que=max(datas) if datas else None, avisos=avisos)
    if volta is not None:
        avisos += [f"critérios do TQS: {a}" for a in vt.aplicar(edificio, volta)]
    elif not any("critérios do TQS em" in a for a in avisos):
        fck_lido = ed.fck is not None and ed.fck.vigas_lajes is not None
        avisos.append("sem os critérios lidos pela API do TQS (rode tools/tqs_ponte/ler_do_tqs.py): "
                      + ("" if fck_lido else "fck, ") + "CAA, cobrimentos, vento e casos adicionais ficam os do "
                      "Estructo (PB.3)" + ("; o fck veio dos critérios em texto da raiz (T.10o)" if fck_lido else ""))
    if ed.armaduras:
        avisos += armaduras_das_vigas(ed, edificio)
        avisos += armaduras_dos_pilares(ed, edificio)
        avisos += armaduras_das_lajes(ed, edificio)
        avisos += armaduras_dos_blocos(ed, edificio, numeros)
        avisos += armaduras_das_sapatas(ed, edificio)
        from estructo.tqs.reserva_dxf import aplicar_na_importacao
        pastas = {pav.id: p.ldf.parent for p in ed.plantas for pav in edificio.pavimentos if pav.nome == p.nome}
        avisos += aplicar_na_importacao(ed.pasta, edificio, pastas)   # T.5/T.8: o DXF só para o elemento sem DWG
        avisos += tabelas_de_ferros(ed, edificio)
        from estructo.tqs.forma_importada import registrar
        registrar(edificio)              # T.9: a fôrma da importação, para marcar o detalhe quando ela mudar
    # T.10 (Eng. Rodrigo, 06/12/2026, cartão «Trazer as cotas do TQS»): as cotas da fôrma do TQS entram na planta
    from estructo.tqs.cotas_forma import importar_cotas
    pastas = {pav.id: p.ldf.parent for p in ed.plantas if p.ldf is not None
              for pav in edificio.pavimentos if pav.nome == p.nome}
    avisos += importar_cotas(edificio, pastas)
    # D-1499 (10/12/2026): painel sem laje sem X na fôrma editada do escritório = piso sobre o solo (sem X)
    from estructo.tqs.pisos_solo import importar_pisos_sobre_solo
    avisos += importar_pisos_sobre_solo(edificio, pastas)
    # D-1602 (10/12/2026): a sigla do pavimento pela prancha de fôrmas da entrega na pasta da planta
    from estructo.tqs.siglas_pavimentos import importar_siglas
    avisos += importar_siglas(edificio, pastas)
    # EO.2 (07/12/2026): os cortes do edifício marcados nas pranchas de fôrmas do TQS (posições da entrega)
    from estructo.tqs.cortes_dxf import importar_cortes
    avisos += importar_cortes(edificio, pastas)
    # OBRA-3 R02 folha 023 (Eng. Rodrigo, 10/12/2026): os cortes rebatidos da prancha de fôrmas do TQS (SECVIGA)
    from estructo.tqs.cortes_rebatidos_dxf import importar_cortes_rebatidos
    avisos += importar_cortes_rebatidos(edificio, pastas)
    # VI.10d2b (OBRA-4): as RPUs do editor de lajes protendidas do TQS, pelos binários da planta (D-1261)
    from estructo.tqs.importar_rpus import importar_rpus
    avisos += importar_rpus(edificio, pastas)
    # OBRA-3 R02 (09/12/2026): os cabos e a tabela de protensão das vigas protendidas (PRO####E/T.DXF da planta)
    from estructo.tqs.cabos_vigas import importar_cabos_das_vigas
    avisos += importar_cabos_das_vigas(edificio, pastas)
    # D-2079 (13/12/2026, OBRA-7): o redutor de sobrecarga de cada piso (caso ACID_R dos pilares e fundações)
    from estructo.tqs.redutores_sobrecarga import importar as importar_redutores
    avisos += importar_redutores(edificio, ed.pasta)
    from estructo.tqs.temperatura import importar as importar_temperatura
    avisos += importar_temperatura(edificio, ed.pasta)                      # TR.3 (D-2741)
    # EO.1 folha 002 (08/12/2026, OBRA-3): o tipo de fundação dos Dados do edifício pelo que veio do TQS, para o
    # corte esquemático desenhar as sapatas (ou os blocos) e o solo como a entrega
    edificio.fundacao = tipo_de_fundacao(edificio)
    return edificio, [*ed.avisos, *avisos_tabela, *avisos]


def ler_modelo_porfor(conteudo: bytes | str) -> str | None:
    """VI.2b (ADR-0016): o modelo estrutural da listagem do pórtico do TQS (ESPACIAL/PORFOR.LST), bloco «Modelo das
    lajes»: «vigas, pilares e lajes discretizados» = Modelo VI (laje no pórtico); outro texto do bloco = Modelo IV.
    None se o bloco não está na listagem."""
    texto = conteudo.decode("latin-1") if isinstance(conteudo, bytes) else conteudo
    linhas = [_normal(x) for x in texto.splitlines()]
    for i, linha in enumerate(linhas):
        if linha.strip().startswith("modelo das lajes"):
            for seguinte in linhas[i + 1:i + 5]:
                t = seguinte.strip(" =\t")
                if not t:
                    continue
                return "VI" if "lajes discretizados" in t else "IV"
    return None


def modelo_do_porfor(pasta, edificio) -> list[str]:
    """Aplica `ler_modelo_porfor` ao edifício (a API do TQS, `volta`, ainda pode trocar depois)."""
    arq = Path(pasta) / "ESPACIAL" / "PORFOR.LST"
    if not arq.is_file():
        return []
    modelo = ler_modelo_porfor(arq.read_bytes())
    if modelo is None or modelo == edificio.modelo_estrutural:
        return []
    edificio.modelo_estrutural = modelo
    return [f"modelo estrutural {modelo} lido do ESPACIAL/PORFOR.LST do TQS (Modelo das lajes)"]


def tipo_de_fundacao(edificio) -> str:
    """«Sapatas» ou «Blocos sobre estacas» pelo elemento de fundação que o modelo tem (o que tiver mais, havendo
    os dois); sem nenhum, o que já estava nos Dados do edifício."""
    n_sap = sum(len(getattr(p, "sapatas", ()) or ()) for p in edificio.pavimentos)
    n_blo = sum(len(getattr(p, "blocos", ()) or ()) for p in edificio.pavimentos)
    if not n_sap and not n_blo:
        return edificio.fundacao
    return "Sapatas" if n_sap >= n_blo else "Blocos sobre estacas"


def armaduras_das_vigas(ed: EdificioPasta, edificio) -> list[str]:
    """T.5N2: grava em cada viga importada a armadura do desenho DWG do TQS (`<planta>\\VIGAS`, pelo NOMVIG.DAT).
    Só lê os desenhos. Devolve os avisos (um resumo por planta e os desenhos que não puderam ser lidos)."""
    from estructo.tqs.armadura_vigas import (bitolas_fora_da_norma, criar_furos, desenho_pelo_numero, ler_viga,
                                             mapa_de_vigas)
    from estructo.tqs.dwg_ferros import ErroDWGTQS
    avisos: list[str] = []
    for p in ed.plantas:
        pasta = next((d for d in p.ldf.parent.iterdir() if d.is_dir() and d.name.upper() == "VIGAS"), None)
        if pasta is None:
            continue
        mapa = mapa_de_vigas(pasta)
        pav = next((x for x in edificio.pavimentos if x.nome == p.nome), None)
        if pav is None or not mapa or pav.vigas and all(v.perfil for v in pav.vigas):       # MET.21d: aço não tem armadura
            continue
        for v in pav.vigas:                     # D-1692: a viga fora do NOMVIG.DAT pelo número do desenho
            if v.nome not in mapa and (arq := desenho_pelo_numero(pasta, mapa, v.nome)) is not None:
                mapa[v.nome] = arq
        lidas = 0
        for v in pav.vigas:
            arq = mapa.get(v.nome)
            if arq is None or v.perfil:
                continue
            try:
                dados = ler_viga(arq)
            except (OSError, ErroDWGTQS) as erro:
                avisos.append(f"{p.nome}: armadura de {v.nome} não lida do {arq.name} ({erro})")
                continue
            fora = bitolas_fora_da_norma(dados)
            if fora:
                avisos.append(f"{p.nome}: armadura de {v.nome} não importada do {arq.name}: ø "
                              + ", ".join(f"{b:g}" for b in fora) + " não é bitola nominal (NBR 7480); o TQS desenha "
                              "ø50 onde não achou solução (veja o ESTRIB.LST da viga)")
                continue
            v.armadura_tqs = dados
            lidas += 1
            avisos += criar_furos(edificio, pav, v)
        avisos += igualar_protendidas_do_tqs(pav)
        sem = sorted(v.nome for v in pav.vigas if v.nome not in mapa and not v.perfil)
        avisos.append(f"{p.nome}: armadura de {lidas} viga(s) importada dos desenhos do TQS"
                      + (f"; sem desenho: {', '.join(sem)}" if sem else ""))
    return avisos


def igualar_protendidas_do_tqs(pav) -> list[str]:
    """D-1762 (OBRA-15, 17/12/2026): as vigas PROTENDIDAS igualadas no TQS (título «VPROT304=VPROT305» do desenho do
    grupo) saem num detalhe só no Estructo, como o «Igualar elementos similares» (`igualado` = id da primeira); as
    outras ficam com a tarja de igualada. Os nomes do título valem pelo título do TQS da viga ou pelo nome. As vigas
    comuns não mudam (hipótese: só onde o Eng. Rodrigo pediu)."""
    from estructo.modelo.elementos import viga_protendida
    por_nome = {}
    for v in pav.vigas:
        for n in {v.nome.upper(), (getattr(v, "titulo_tqs", "") or "").upper()} - {""}:
            por_nome.setdefault(n, v)
    avisos: list[str] = []
    feitos: set[str] = set()
    # o desenho mais novo do grupo manda (um desenho velho de uma secundária pode não ter o título do grupo)
    grupos = sorted(((v.armadura_tqs or {}).get("iguais") or [] for v in pav.vigas), key=len, reverse=True)
    for nomes in grupos:
        membros = [por_nome.get(n) for n in nomes]
        if len(nomes) < 2 or any(m is None for m in membros) or not all(viga_protendida(m) for m in membros):
            continue
        if any(m.id in feitos for m in membros):
            continue
        cabeca = membros[0]
        for m in membros:
            m.igualado = cabeca.id
            feitos.add(m.id)
        avisos.append(f"{pav.nome}: vigas protendidas igualadas como no TQS: {'='.join(nomes)}")
    return avisos


def armaduras_dos_blocos(ed: EdificioPasta, edificio, numeros: dict[str, int] | None = None) -> list[str]:
    """T.5N3b: grava em cada bloco importado a armação do desenho DWG do TQS (`<edifício>\\FUNDAC`, pelo NOMBLOF.DAT).
    Só lê os desenhos. Devolve os avisos (um resumo e os desenhos que não puderam ser lidos)."""
    from estructo.tqs.armadura_blocos import ler_bloco, mapa_de_blocos, nomes_por_numero
    from estructo.tqs.dwg_ferros import ErroDWGTQS
    pasta = next((d for d in ed.pasta.iterdir() if d.is_dir() and d.name.upper() == "FUNDAC"), None)
    mapa = mapa_de_blocos(pasta) if pasta is not None else {}
    blocos = [b for p in edificio.pavimentos for b in getattr(p, "blocos", [])]
    if not mapa or not blocos:
        return []
    from estructo.tqs.tabela_ferros import representantes
    igual = representantes(pasta)
    avisos: list[str] = []
    por_numero = nomes_por_numero(pasta)
    for b in blocos:
        # o título do LDF que não é nome de bloco na FUNDAC («0003»): o nome do bloco do mesmo número (o da prancha)
        novo = por_numero.get((numeros or {}).get(b.nome, -1))
        if b.nome not in mapa and novo in mapa:
            avisos.append(f"bloco {b.nome} da fôrma do TQS é o {novo} da FUNDAC (mesmo número); importado como {novo}")
            b.nome = novo
    lidos = 0
    for b in blocos:
        rep = igual.get(b.nome)
        arq = mapa.get(rep) or mapa.get(b.nome)
        if arq is None:
            continue
        try:
            b.armadura_tqs = ler_bloco(arq)
            lidos += 1
            if rep and rep in mapa:
                avisos.append(f"{b.nome}: igual ao {rep} na prancha do TQS; armadura do desenho do {rep} (D-1019)")
        except (OSError, ErroDWGTQS) as erro:
            avisos.append(f"armadura de {b.nome} não lida do {arq.name} ({erro})")
    avisos.append(f"armadura de {lidos} bloco(s) lida dos desenhos do TQS")
    return avisos


def armaduras_das_sapatas(ed: EdificioPasta, edificio) -> list[str]:
    """T.5N3e: grava em cada sapata importada a armação do desenho DWG do TQS (`<edifício>\\FUNDAC`, pelo
    NOMSAPF.DAT). Só lê os desenhos. Devolve os avisos (um resumo e os desenhos que não puderam ser lidos)."""
    from estructo.tqs.armadura_sapatas import ler_sapata, mapa_de_sapatas
    from estructo.tqs.dwg_ferros import ErroDWGTQS
    pasta = next((d for d in ed.pasta.iterdir() if d.is_dir() and d.name.upper() == "FUNDAC"), None)
    mapa = mapa_de_sapatas(pasta) if pasta is not None else {}
    sapatas = [s for p in edificio.pavimentos for s in getattr(p, "sapatas", [])]
    if not mapa or not sapatas:
        return []
    avisos: list[str] = []
    from estructo.tqs.tabela_ferros import representantes
    igual = representantes(pasta)
    lidas = 0
    for s in sapatas:
        rep = igual.get(s.nome)
        arq = mapa.get(rep) or mapa.get(s.nome)
        if arq is None:
            continue
        try:
            s.armadura_tqs = ler_sapata(arq)
            lidas += 1
            if rep and rep in mapa:
                avisos.append(f"{s.nome}: igual à {rep} na prancha do TQS; armadura do desenho da {rep} (D-1019)")
        except (OSError, ErroDWGTQS) as erro:
            avisos.append(f"armadura de {s.nome} não lida do {arq.name} ({erro})")
    sem = sorted(s.nome for s in sapatas if s.nome not in mapa)
    avisos.append(f"armadura de {lidas} sapata(s) lida dos desenhos do TQS" + (f"; sem desenho: {', '.join(sem)}"
                                                                               if sem else ""))
    return avisos


def tabelas_de_ferros(ed: EdificioPasta, edificio) -> list[str]:
    """T.6: junta à armadura importada de cada elemento a linha da tabela de ferros do TQS (`<prancha>_TB.LST`), em
    `armadura_tqs["tabela"]` ([aço, pos, ø, quantidade, C unitário, C total]); as lajes pelo título «<planta> -
    ARMADURA POSITIVA/NEGATIVA». A conferência com o detalhe é a do «Conferir aço»
    (`tqs.conferencia`)."""
    from estructo.tqs.tabela_ferros import resumos_da_pasta, tabela_dos_lances, tabelas_da_pasta
    tabelas = tabelas_da_pasta(ed.pasta)
    if not tabelas:
        return []
    resumos = resumos_da_pasta(ed.pasta)              # T.6c: o resumo de aço da prancha do elemento

    def em_lista(posicoes):
        return [[t.aco, t.pos, t.bitola, t.quantidade, t.unitario, t.total] + ([True] if t.variavel else []) for t in posicoes]

    def linhas(nome):
        return em_lista(tabelas.get(nome, []))
    com, sem = 0, []
    elementos = [*edificio.pilares, *(x for pav in edificio.pavimentos
                                      for x in (*pav.vigas, *getattr(pav, "blocos", []), *getattr(pav, "sapatas", [])))]
    for x in elementos:
        if getattr(x, "armadura_tqs", None) and x.armadura_tqs.get("partes"):
            # T.7c: o pilar detalhado lance a lance tem uma tabela por lance
            juntas = tabela_dos_lances([n for n in (getattr(x, "titulo_tqs", ""), x.nome) if n], x.armadura_tqs["partes"], tabelas)
            if juntas:
                x.armadura_tqs["tabela"] = em_lista(juntas)
                com += 1
            else:
                sem.append(x.nome)
        elif getattr(x, "armadura_tqs", None):
            # T.7b: o TQS lista o elemento pelo título («PB1», «VP102»), que o modelo guarda ao lado do nome (P901, V902)
            nome = next((n for n in (getattr(x, "titulo_tqs", ""), x.nome) if n and n in tabelas), None)
            if nome is not None:
                x.armadura_tqs["tabela"] = linhas(nome)
                if nome in resumos:
                    x.armadura_tqs["resumo"] = resumos[nome]
                com += 1
            else:
                sem.append(x.nome)
    for pav in edificio.pavimentos:
        for face, dados in (getattr(pav, "armadura_lajes_tqs", None) or {}).items():
            nome = f"{pav.nome} - ARMADURA {'POSITIVA' if face == 'inferior' else 'NEGATIVA'}"
            if nome in tabelas:
                dados["tabela"] = linhas(nome)
                if nome in resumos:
                    dados["resumo"] = resumos[nome]
                com += 1
            else:
                sem.append(nome)
    return [f"tabela de ferros do TQS lida para {com} elemento(s) com armadura importada"
            + (f"; sem tabela: {', '.join(sem)}" if sem else "")]


def _tirar_bitolas_sem_solucao(planta: str, dados: dict) -> list[str]:
    """D-1690 (OBRA-9 Superior, 10/12/2026): o TQS desenha ø50 nas posições de laje sem solução, como nas vigas
    (`armadura_vigas.bitolas_fora_da_norma`). A posição sai da armação importada, com aviso; o resto da planta fica.
    Antes, a barra ø50 derrubava as plantas de lajes do pavimento inteiro («ø 50.0 não é bitola nominal»)."""
    from estructo.desenho import ferros as fe
    nominais = {b for bs in fe.BITOLAS.values() for b in bs}
    avisos = []
    for d in dados.values():
        fora = [f for f in d.get("ferros", ()) if float(f["phi"]) not in nominais]
        if not fora:
            continue
        d["ferros"] = [f for f in d["ferros"] if f not in fora]
        texto = ", ".join(f"N{f.get('n_tqs', f['n'])} ø{float(f['phi']):g}" for f in fora)
        aviso = (f"{planta}: {texto} de {', '.join(d.get('arquivos', ()))} fora da armação importada: não é bitola "
                 "nominal (NBR 7480); o TQS desenha ø50 onde não achou solução")
        d.setdefault("avisos", []).append(aviso)
        avisos.append(aviso)
    return avisos


def armaduras_das_lajes(ed: EdificioPasta, edificio) -> list[str]:
    """T.5N3c: grava em cada planta importada a armação das lajes dos desenhos ARP/ARN do TQS da pasta da planta. Só
    lê os desenhos. Devolve os avisos (um resumo por planta e os desenhos que não puderam ser lidos)."""
    from estructo.tqs.armadura_lajes import INFERIOR, ler_planta
    from estructo.tqs.dwg_ferros import ErroDWGTQS
    avisos: list[str] = []
    for p in ed.plantas:
        pav = next((x for x in edificio.pavimentos if x.nome == p.nome), None)
        if pav is None:
            continue
        try:
            dados = ler_planta(p.ldf.parent)
        except (OSError, ErroDWGTQS) as erro:
            avisos.append(f"{p.nome}: armação das lajes não lida ({erro})")
            continue
        # D-1743: a parte da planta que o desenhista moveu no desenho do TQS volta às lajes do modelo
        from estructo.tqs.armadura_lajes import ajustar_partes_movidas
        avisos += [f"{p.nome}: {a}" for a in ajustar_partes_movidas(
            dados, [(lj.nome, list(lj.contorno)) for lj in getattr(pav, "lajes", [])],
            sorted({round(float(v.b) * 50.0, 1) for v in getattr(pav, "vigas", []) if getattr(v, "b", None)}))]
        deslocamentos = {}
        for d in dados.values():
            d.pop("titulos", None)
            d.pop("vertices", None)
            deslocamentos.update(d.pop("deslocamentos", None) or {})
        avisos += _tirar_bitolas_sem_solucao(p.nome, dados)
        if dados:
            # OBRA-3 R02, folhas 019/020 (09/12/2026): as vigotas e os blocos que o TQS detalhou (TRETAB, TABENC)
            # vão com a positiva, para a folha das treliçadas sair com o detalhamento dele
            from estructo.tqs import vigotas_tqs as vt
            try:
                vigotas = vt.ler_planta(p.ldf.parent) if INFERIOR in dados else None
            except (OSError, ErroDWGTQS) as erro:
                vigotas = None
                avisos.append(f"{p.nome}: vigotas treliçadas do TQS não lidas ({erro})")
            if vigotas:
                aviso = vt.ajustar_partes_movidas(vigotas, deslocamentos,
                                                  [(lj.nome, list(lj.contorno)) for lj in getattr(pav, "lajes", [])])
                if aviso:
                    avisos.append(f"{p.nome}: {aviso}")
                dados[INFERIOR][vt.CHAVE] = vigotas
            pav.armadura_lajes_tqs = dados
            arqs = [a for d in dados.values() for a in d["arquivos"]]
            if vigotas:
                arqs += vigotas["arquivos"]
            avisos.append(f"{p.nome}: armação das lajes importada dos desenhos do TQS ({', '.join(arqs)})")
    return avisos


def armaduras_dos_pilares(ed: EdificioPasta, edificio) -> list[str]:
    """T.5N3: grava em cada pilar importado a armadura do desenho DWG do TQS (`<edifício>\\PILAR`, pelo NUMPIL.DAT).
    Só lê os desenhos. Devolve os avisos (um resumo e os desenhos que não puderam ser lidos)."""
    from estructo.tqs.armadura_pilares import ler_pilares
    pasta = next((d for d in ed.pasta.iterdir() if d.is_dir() and d.name.upper() == "PILAR"), None)
    mapa, avisos = ler_pilares(pasta) if pasta is not None else ({}, [])
    if not mapa and not avisos:
        return []
    from estructo.modelo.barras_de_aco import de_aco
    # MET.21d (rodada EST-MET-10): o pilar em perfil não tem armadura, e a pasta PILAR traz desenho do modelo padrão
    pilares = [p for p in getattr(edificio, "pilares", []) if not de_aco(p)]
    if not pilares:
        return []
    lidos = 0
    for p in pilares:
        dados = mapa.get(p.titulo_tqs) or mapa.get(p.nome)
        if dados is None:
            continue
        p.armadura_tqs = dados
        lidos += 1
    sem = sorted(p.nome for p in pilares if p.nome not in mapa and p.titulo_tqs not in mapa)
    avisos.append(f"armadura de {lidos} pilar(es) importada dos desenhos do TQS" + (f"; sem desenho: {', '.join(sem)}"
                                                                                 if sem else ""))
    return avisos


def ler_tabela_cargas(pasta: str | Path) -> tuple[dict[str, tuple[float, float]] | None, list[str]]:
    """Tabela de cargas do edifício (TABCAR.DAT da raiz, D-521) no formato das expressões do LDF; sem ela, as
    cargas dadas por nome ficam fora, com aviso."""
    from estructo.tqs.tabcar import ler_tabcar, tabela_para_ldf
    arq = _arquivo(Path(pasta), "TABCAR", "dat")
    if arq is None:
        return None, []
    try:
        cargas, avisos = ler_tabcar(arq.read_bytes())
    except ValueError as erro:
        return None, [f"TABCAR.DAT não lida ({erro}): cargas dadas por nome da tabela ficam fora"]
    return tabela_para_ldf(cargas), avisos


def ler_pisos_auxiliares(conteudo: bytes | str) -> dict[str, list[float]]:
    """D-2017 (VI.10d8k, OBRA-4 02-01_PAV-LAZER): desnível (m, positivo para baixo) de cada piso auxiliar por planta, do
    `MODELPAVX.DAT` da raiz (XML do modelador: `CModelPavDad` com `m_nompav` e a lista `m_edifpaxlis/m_dfspiso` de
    `CEdifPax`). O item 0 é o próprio piso (0,0); o item k é o PAX k. Conferido na OBRA-4 com o .POR do TQS (PAX 1 do
    lazer 0,45 m: nós das vigas V109/V111/V138/V916 a 2,56 m = 3,01 − 0,45) e com o ESCADAS.DAT (PAX 2 1,555 m). Chave:
    nome da planta em maiúsculas; sem PAX (só o item 0), a planta fica de fora. Só leitura."""
    texto = conteudo if isinstance(conteudo, str) else texto_de_bytes(conteudo)
    saida: dict[str, list[float]] = {}
    for bloco in re.findall(r"<CModelPavDad>(.*?)</CModelPavDad>", texto, re.S):
        nome = re.search(r"<m_nompav>(.*?)</m_nompav>", bloco, re.S)
        lista = re.search(r"<m_edifpaxlis>(.*?)</m_edifpaxlis>", bloco, re.S)
        if nome is None or lista is None:
            continue
        valores = []
        for pax in re.findall(r"<CEdifPax>(.*?)</CEdifPax>", lista.group(1), re.S):
            v = re.search(r"<m_dfspiso>\s*([-+0-9.eE]+)\s*</m_dfspiso>", pax)
            if v is None:
                break
            valores.append(float(v.group(1)))
        if len(valores) > 1:
            saida[nome.group(1).strip().upper()] = valores
    return saida


def pisos_auxiliares_da_pasta(pasta: str | Path) -> tuple[dict[str, list[float]], list[str]]:
    """`ler_pisos_auxiliares` do MODELPAVX.DAT da raiz; sem ele ou ilegível, nada (fica a dedução da D-112)."""
    arq = _arquivo(Path(pasta), "MODELPAVX", "dat")
    if arq is None:
        return {}, []
    try:
        return ler_pisos_auxiliares(arq.read_bytes()), []
    except (ValueError, UnicodeDecodeError) as erro:
        return {}, [f"MODELPAVX.DAT não lido ({erro}): desnível dos pisos auxiliares deduzido (D-112)"]

