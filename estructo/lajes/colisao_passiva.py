"""LP.8b: colisão dos cabos das lajes protendidas com a armadura passiva do pavimento, sem Qt.

A LP.8 pôs os cabos no 3D (`lajes.cabos_3d`) com a verificação de colisões da janela 3D única (cruzamento das duas
direções, cobrimento, fora do concreto). Aqui entra a passiva do mesmo pavimento, na geometria real (Eng. Rodrigo,
07/12/2026: sem multiplicador), e o choque de cada cordoalha com ela:

- **Positivos, negativos e barras sobre o pilar**: as plantas de armação das lajes gravadas no edifício
  (`aplicacoes.laje_desenho`, positiva e negativa, com o negativo e as barras de baixo sobre o pilar da laje lisa, L.7c1
  e colapso progressivo). O 3D de cada planta é o do editor (`colisao.colocacao.barras_laje`): x e y do modelo, topo
  das lajes em z = 0 (D-552). Cada barra sobe até o topo do sólido da laje dela na ocorrência dos cabos (o mesmo
  encaixe do IFC, `bim.exportar_ifc._barras_das_lajes`).
- **Armadura de punção**: as peças do CalcPunc gravadas no detalhe de punção (`aplicacoes.puncao_desenho.
  geometria_3d`): cada perna vertical (pente, estribo fechado, conector) de eixo a c + ø/2 do fundo até c + ø/2 do
  topo, e os porta-estribos (em cima e embaixo, por dentro das pernas). Hipóteses na D-1270.

Choque (C1 de `colisao.ocorrencias`, o mesmo da janela 3D): a distância entre os eixos menor que a soma dos raios
envolventes; a cordoalha com a capa de PEAD (15 mm), a barra com o envolvente das nervuras. Só os pares cabo × passiva
entram aqui: cabo × cabo é a interferência da LP.5b/LP.8 e passiva × passiva é a do detalhe da laje.

Correção proposta (o projetista decide; nada é movido sozinho):
- barra deitada (positivo, negativo, porta-estribo): no cruzamento em planta a menor distância é a vertical, então
  basta mudar a altura do cabo ali: afastar a diferença entre o mínimo e a distância atual (abaixar com a barra por
  cima, levantar com ela por baixo) ou, se isso fere o cobrimento do cabo (tabela 7.2), passar para o outro lado da
  barra (a distância atual mais o mínimo). Vale o menor que cabe; nenhum cabe: o primeiro, marcado.
- perna vertical (punção): mudar a altura não resolve; desviar o cabo em planta (grips, até 1/12, LP.6) ou
  deslocar a perna.

Unidades: m (coordenadas), mm (bitolas e folgas nas mensagens), cm (alturas do cabo, como no editor).
"""
from __future__ import annotations

import math
from dataclasses import dataclass, field, replace

from estructo.colisao import barra3d as b3
from estructo.colisao import distancia as dist
from estructo.colisao import ocorrencias as oc
from estructo.geometria import poligonos as pg

CODIGO = "LP-COL-01"                    # código estável do aviso na Central
ORIGEM = "lajes protendidas"            # origem na Central de avisos (`avisos.LAJES_PROTENDIDAS`)
VERTICAL = 0.7                          # |dz|/comprimento acima disto: o trecho da barra é vertical (perna)
FACE_POS, FACE_NEG, PUNCAO = "positiva", "negativa", "punção"


@dataclass(frozen=True)
class ColisaoCaboPassiva:
    """Um choque de uma cordoalha com uma barra passiva, no ponto de menor folga."""
    cordoalha: str                      # id da cordoalha («F5.1 C2»)
    cabo_id: str
    feixe: str
    barra: str                          # id da barra passiva («negativa N3#4», «punção P12 N1 perna 7»)
    posicao: str                        # «N3 negativa», «N1 punção P12» (para agrupar)
    elemento: str                       # laje (ou pilar, na punção) da barra
    ponto: tuple                        # m, mundo: o meio entre os eixos
    distancia: float                    # m, entre os eixos
    limite: float                       # m, a soma dos raios envolventes
    vertical: bool                      # a barra é uma perna vertical (punção)
    acima: bool                         # a barra passa por cima do eixo do cabo
    ajuste: float                       # m: quanto o cabo tem de descer (−) ou subir (+); lateral, se `vertical`
    altura_atual: float | None          # cm, eixo do cabo acima do fundo local
    altura_proposta: float | None       # cm (None: perna vertical)
    cabe: bool                          # a altura proposta respeita o cobrimento do cabo nas duas faces

    @property
    def folga(self) -> float:
        """m, negativa: quanto falta de distância entre as superfícies."""
        return self.distancia - self.limite

    def mensagem(self) -> str:
        f = abs(self.folga) * 1000.0
        base = f"Cabo {self.cordoalha} × {self.posicao} ({self.elemento}): faltam {_mm(f)} entre a capa e a barra"
        if self.vertical:
            peca = "a perna" if self.barra.startswith(PUNCAO) else "o gancho"
            return (f"{base}; trecho vertical: desviar o cabo em planta pelo menos {_mm(self.ajuste * 1000.0)} "
                    f"(grips, até 1/12) ou deslocar {peca}.")
        verbo = "abaixar" if self.ajuste < 0 else "levantar"   # a altura nova pode tocar outra camada: a lista
        #                                                         refeita depois da correção mostra
        txt = f"{base}; {verbo} o cabo {_mm(abs(self.ajuste) * 1000.0)}"
        if self.altura_atual is not None and self.altura_proposta is not None:
            txt += f" (altura {_cm(self.altura_atual)} → {_cm(self.altura_proposta)} cm)"
        if not self.cabe:
            return txt + ", mas a altura nova fere o cobrimento do cabo: rever a passiva."
        lado = (self.ajuste > 0) == self.acima                   # passa para o outro lado da barra
        return txt + (", por cima da barra; confira a camada seguinte." if lado and self.ajuste > 0 else
                      ", por baixo da barra; confira a camada seguinte." if lado else ".")


def _mm(v: float) -> str:
    return f"{v:.1f}".replace(".", ",") + " mm"


def _cm(v: float) -> str:
    return f"{v:.1f}".replace(".", ",")


# --- a passiva do pavimento no mundo ------------------------------------------------------------------------------
@dataclass
class Passiva:
    barras: list = field(default_factory=list)          # Barra3D no mundo
    contatos: set = field(default_factory=set)          # malhas amarradas (contato esperado)
    avisos: list[str] = field(default_factory=list)
    documentos: int = 0                                 # plantas e detalhes de punção usados


def documentos_do_pavimento(edificio, pavimento) -> list:
    """As plantas de armação das lajes (positiva e negativa) e os detalhes de punção do pavimento gravados no edifício,
    o mesmo critério do seletor do editor de lajes (`lajes.visualizar.plantas_do_pavimento`)."""
    lajes = {la.id for la in pavimento.lajes}
    saida = []
    for d in getattr(edificio, "documentos", ()) or ():
        a = d.aplicacao if isinstance(d.aplicacao, dict) else {}
        if a.get("tipo") == "laje" and "face" in a and (
                getattr(d, "pavimento_id", None) == pavimento.id or lajes & set(map(str, a.get("lajes") or ()))):
            saida.append(d)
        elif a.get("tipo") == "puncao" and getattr(d, "pavimento_id", None) == pavimento.id:
            saida.append(d)
    return saida


def _laje_em(prismas, p) -> object | None:
    """O prisma «Laje» que contém o ponto em planta; com prismas sobrepostos (capitel, ábaco), o que contém a cota
    do ponto (3D) ou, sem ela, o primeiro."""
    achados = [q for q in prismas if q.tipo == "Laje"
               and pg.ponto_no_poligono((float(p[0]), float(p[1])), q.contorno) != pg.FORA]
    if len(p) > 2:
        dentro = [q for q in achados if float(q.z0) - 1e-9 <= float(p[2]) <= float(q.z1) + 1e-9]
        if dentro:
            return dentro[0]
    return achados[0] if achados else None


def _subir(b: b3.Barra3D, dz: float, novo_id: str) -> b3.Barra3D:
    """A barra no mundo, só para o choque (C1/C2): o cobrimento e a concretagem dela são os do detalhe da laje."""
    return replace(b, id=novo_id, pontos=tuple((p[0], p[1], p[2] + dz) for p in b.pontos), so_choque=True)


def passiva_do_pavimento(edificio, pavimento, concreto, documentos=None) -> Passiva:
    """A passiva do pavimento em 3D, no mundo, na ocorrência dos prismas `concreto` (os de `cabos_3d.Cabos3D`).
    `documentos`: os do pavimento (padrão: `documentos_do_pavimento`)."""
    from estructo.colisao import colocacao as co
    docs = documentos_do_pavimento(edificio, pavimento) if documentos is None else list(documentos)
    saida = Passiva()
    topos: dict = {}
    for p in concreto:
        if p.tipo == "Laje":
            topos[p.elemento_id] = max(topos.get(p.elemento_id, float("-inf")), float(p.z1))
    for doc in docs:
        app = doc.aplicacao or {}
        nome_doc = str(getattr(doc, "nome", "") or "")
        if app.get("tipo") == "puncao":
            _puncao(saida, app, concreto, topos, nome_doc)
            continue
        try:
            barras, _hosp, contatos, _grupos = co.barras_laje(doc)
        except ValueError:                       # tabela ou detalhe sem planta de armação
            continue
        except Exception as erro:                # noqa: BLE001 — documento antigo sem os dados do 3D
            saida.avisos.append(f"{nome_doc}: sem armadura 3D ({str(erro)[:120]})")
            continue
        face = FACE_NEG if app.get("face") == "superior" else FACE_POS
        ids = {str(l.get("nome", "")).strip().upper(): l.get("id") for l in app.get("lajes_3d") or ()}
        novos: dict = {}
        sem_solido = set()
        for b in barras:
            laje = str(b.elemento or "").strip().upper()
            topo = topos.get(ids.get(laje))
            if topo is None:
                sem_solido.add(b.elemento)
                continue
            nid = f"{face} {b.id}"
            novos[b.id] = nid
            saida.barras.append(_subir(b, topo, nid))
        saida.contatos |= {frozenset(novos[i] for i in par) for par in contatos
                           if len(par) == 2 and all(i in novos for i in par)}
        for nome in sorted(map(str, sem_solido)):
            saida.avisos.append(f"{nome_doc}: {nome} sem sólido no 3D, barras de fora")
        saida.documentos += 1
    return saida


def _puncao(saida: Passiva, app: dict, concreto, topos: dict, nome_doc: str) -> None:
    """As peças do detalhe de punção (D-1270). Perna: eixo vertical de fundo + c + ø/2 até topo − c − ø/2. Porta-estribo
    (2 camadas): por dentro das pernas, eixo a c + ø_perna + ø_porta/2 de cada face (o fechado abraça o porta-estribo)."""
    g = app.get("pecas_3d")
    if not g:
        saida.avisos.append(f"{nome_doc}: detalhe de punção sem as peças 3D (refaça o detalhamento)")
        return
    topo = topos.get(g.get("laje_id"))
    if topo is None and g.get("pernas"):
        q = _laje_em(concreto, g["pernas"][0][:2])
        topo = float(q.z1) if q is not None else None
    if topo is None:
        saida.avisos.append(f"{nome_doc}: laje do pilar sem sólido no 3D, punção de fora")
        return
    h, c = float(g["h"]) / 100.0, float(g["cobrimento"]) / 100.0
    fundo = topo - h
    nome = nome_doc.replace("Punção", "").strip() or "pilar"
    for k, (x, y, phi, pos) in enumerate(g.get("pernas") or (), start=1):
        r = float(phi) / 2000.0
        saida.barras.append(b3.Barra3D(f"punção {nome} {pos} perna {k}", ((x, y, fundo + c + r), (x, y, topo - c - r)),
                                       bitola=float(phi), papel="estribo", uso="estribo", marca=None,
                                       elemento=nome, sem_c2=True, so_choque=True))
    # o porta-estribo fica por dentro da perna mais grossa do detalhe (as pernas têm a bitola da posição delas)
    phi_perna = max([float(q[2]) for q in g.get("pernas") or ()] or [float(g.get("phi") or 0.0)]) / 1000.0
    for k, (a, b, phi, camadas, pos) in enumerate(g.get("retas") or (), start=1):
        r = float(phi) / 2000.0
        zs = [topo - c - phi_perna - r] + ([fundo + c + phi_perna + r] if int(camadas) >= 2 else [])
        for j, z in enumerate(zs):
            saida.barras.append(b3.Barra3D(f"punção {nome} {pos} porta {k}{'ab'[j]}", ((a[0], a[1], z), (b[0], b[1], z)),
                                           bitola=float(phi), papel="longitudinal", marca=None, elemento=nome,
                                           sem_c2=True, so_choque=True))
    saida.documentos += 1


# --- os choques ---------------------------------------------------------------------------------------------------
def _posicao_da_barra(b: b3.Barra3D) -> str:
    """«N3 negativa», «N1 punção P12» (a posição, para agrupar as barras da mesma faixa)."""
    if b.id.startswith(PUNCAO):
        partes = b.id.split()
        return f"{partes[2]} punção {partes[1]}" if len(partes) >= 3 else b.id
    face, _, resto = b.id.partition(" ")
    return f"{resto.split('#')[0]} {face}"


def _mais_proximos(a: b3.Barra3D, b: b3.Barra3D):
    """(distância, ponto no eixo de a, ponto no eixo de b, trecho de b) pelos trechos retos das poligonais."""
    melhor = None
    for i in range(len(a.pontos) - 1):
        for j in range(len(b.pontos) - 1):
            d, p, q = dist.segmentos(a.pontos[i], a.pontos[i + 1], b.pontos[j], b.pontos[j + 1])
            if melhor is None or d < melhor[0]:
                melhor = (d, p, q, (b.pontos[j], b.pontos[j + 1]))
    return melhor


def colisoes(cordoalhas, passiva, concreto=(), cobrimento: float = 0.030,
             cordoalhas_info=None) -> list[ColisaoCaboPassiva]:
    """Os choques cordoalha × passiva. `cordoalhas`: as `Barra3D` das cordoalhas (`colocacao.barras_cabos_laje`, papel
    «cordoalha», envolvente = capa); `passiva`: as `Barra3D` da passiva no mundo; `concreto`: os prismas da ocorrência
    (o fundo local para a altura do cabo); `cobrimento` (m): o do cabo, para dizer se a altura nova cabe;
    `cordoalhas_info`: {id: `cabos_3d.Cordoalha3D`} (cabo e feixe)."""
    info = cordoalhas_info or {}
    cabos = {b.id for b in cordoalhas}
    todas = list(cordoalhas) + list(passiva)
    if len({b.id for b in todas}) != len(todas):
        raise ValueError("ids repetidos entre cordoalhas e passiva")
    por_id = {b.id: b for b in todas}
    saida = []
    for o in oc.interpenetracoes(todas, so_entre=cabos):     # RR.5: sem os pares passiva × passiva (descartados)
        a_id, b_id = o.ids
        if (a_id in cabos) == (b_id in cabos):        # cabo × cabo ou passiva × passiva: fora daqui
            continue
        cid, pid = (a_id, b_id) if a_id in cabos else (b_id, a_id)
        cab, bar = por_id[cid], por_id[pid]
        d, pc, pb, (q0, q1) = _mais_proximos(cab, bar)
        lim = (cab.diametro(True) + bar.diametro(True)) / 2000.0
        L = math.dist(q0, q1)
        vertical = L > 1e-9 and abs(q1[2] - q0[2]) / L > VERTICAL
        acima = pb[2] > pc[2]
        lam = _laje_em(concreto, pc)
        atual = (pc[2] - float(lam.z0)) * 100.0 if lam is not None else None
        if vertical:
            dh = math.hypot(pc[0] - pb[0], pc[1] - pb[1])
            ajuste, proposta, cabe = max(lim - dh, 0.0), None, True
        else:
            dv = abs(pc[2] - pb[2])
            # o lado de cá (afastar a diferença) ou passar para o outro lado da barra (dv + mínimo): o menor que cabe
            # no cobrimento do cabo; nenhum cabe: o do lado de cá, marcado
            longe = -1.0 if acima else 1.0
            opcoes = [longe * max(lim - dv, 0.0), -longe * (lim + dv)]

            def cabe_em(aj: float) -> bool:
                if lam is None:
                    return True
                r = cab.diametro(True) / 2000.0
                z = pc[2] + aj
                return float(lam.z0) + cobrimento + r - 1e-9 <= z <= float(lam.z1) - cobrimento - r + 1e-9
            boas = [a for a in opcoes if cabe_em(a)]
            ajuste = min(boas, key=abs) if boas else opcoes[0]
            cabe = bool(boas)
            proposta = atual + ajuste * 100.0 if atual is not None else None
        ci = info.get(cid)
        meio = tuple((pc[k] + pb[k]) / 2.0 for k in range(3))
        saida.append(ColisaoCaboPassiva(
            cid, getattr(ci, "cabo_id", ""), getattr(ci, "feixe", ""), pid, _posicao_da_barra(bar),
            str(bar.elemento or ""), meio, d, lim, vertical, acima, ajuste, atual, proposta, cabe))
    saida.sort(key=lambda c: (c.folga, c.cordoalha, c.barra))
    return saida


def agrupar(lista) -> list[tuple[str, str, list[ColisaoCaboPassiva]]]:
    """Uma linha por cabo × posição passiva (as barras da mesma faixa cruzam o cabo em série), na ordem do pior."""
    grupos: dict = {}
    for c in lista:
        grupos.setdefault((c.cabo_id or c.cordoalha.split(" C")[0], c.posicao), []).append(c)
    return sorted(((k[0], k[1], v) for k, v in grupos.items()), key=lambda g: (g[2][0].folga, g[0], g[1]))


def resumo(grupo: list[ColisaoCaboPassiva]) -> str:
    """O texto de um grupo: o pior choque e quantas barras da posição o cabo cruza."""
    pior = grupo[0]
    n = len({c.barra for c in grupo})
    return pior.mensagem() + (f" {n} barras da posição cruzam o feixe." if n > 1 else "")


@dataclass
class VerificacaoPavimento:
    colisoes: list[ColisaoCaboPassiva] = field(default_factory=list)
    avisos: list[str] = field(default_factory=list)
    documentos: int = 0
    passiva: Passiva | None = None
    cabos: object | None = None                         # cabos_3d.Cabos3D


def verificar_pavimento(edificio, pavimento, documentos=None) -> VerificacaoPavimento:
    """Os cabos do pavimento (1ª ocorrência, como a vista espacial) contra a passiva gravada dele."""
    from estructo.colisao import colocacao as co
    from estructo.lajes import cabos_3d as c3
    saida = VerificacaoPavimento()
    if not [c for c in getattr(pavimento, "cabos_laje", ()) or () if c.alturas]:
        return saida
    docs = documentos_do_pavimento(edificio, pavimento) if documentos is None else list(documentos)
    if not docs:
        saida.avisos.append(f"{pavimento.nome}: sem a passiva detalhada das lajes, colisão cabo × passiva não verificada")
        return saida
    res = c3.cabos_3d(edificio, pavimento, ocorrencia=c3.PRIMEIRA)
    cob = c3.cobrimento_dos_cabos(edificio)
    cords, _h, _c, _p = co.barras_cabos_laje(res, cobrimento=cob)
    pas = passiva_do_pavimento(edificio, pavimento, res.concreto, docs)
    saida.passiva, saida.cabos, saida.documentos = pas, res, pas.documentos
    saida.avisos += pas.avisos
    saida.colisoes = colisoes(cords, pas.barras, res.concreto, cob, {c.id: c for c in res.cordoalhas})
    return saida


# RR.7 (15/12/2026): os avisos de cada pavimento guardados pelo valor do que a conta lê ({id do edifício e do
# pavimento: (chave, avisos)}). O Processar (F5) e o fim do global refaziam a mesma conta com o modelo igual (OBRA-3:
# ~5 s cada vez na nuvem). A chave segue a premissa de `modelo.assinaturas` (toda alteração passa pelos comandos de
# domínio, que gravam listas novas): a planta e os pilares dela (`assinatura_formas`), os dados do edifício e os
# critérios (`assinatura_edificio`) e cada documento da passiva com os objetos dele.
_GUARDADOS: dict = {}


def _chave_do_pavimento(projeto, edificio, pav, docs) -> tuple:
    from estructo import processamento as prc
    from estructo.modelo import assinaturas as asg
    return (prc.assinatura_formas(edificio, pav),
            prc.assinatura_edificio(edificio, getattr(projeto, "criterios", ()) or ()),
            tuple((asg.assinatura(d), tuple(map(asg.assinatura, d.objetos))) for d in docs))


def avisos_de_colisao(projeto, edificio) -> list:
    """Central de avisos (frente do modelo): um ERRO por cabo × posição passiva que se chocam (o detalhe não se
    executa como está), com a correção proposta. Só os pavimentos com cabos gerados e passiva detalhada."""
    saida = []
    for pav in edificio.pavimentos:
        if not [c for c in getattr(pav, "cabos_laje", ()) or () if c.alturas]:
            continue
        docs = documentos_do_pavimento(edificio, pav)
        if not docs:
            continue
        lugar = (edificio.id, pav.id)
        chave = _chave_do_pavimento(projeto, edificio, pav, docs)
        guardado = _GUARDADOS.get(lugar)
        if guardado is not None and guardado[0] == chave:
            saida += guardado[1]
            continue
        avisos = _avisos_do_pavimento(edificio, pav, docs)
        _GUARDADOS[lugar] = (chave, avisos)
        saida += avisos
    return saida


def _avisos_do_pavimento(edificio, pav, docs) -> list:
    from estructo import avisos as av
    try:
        v = verificar_pavimento(edificio, pav, docs)
    except Exception as erro:                       # noqa: BLE001 — a Central não pode cair por um pavimento
        return [av.Aviso(CODIGO, av.AVISO, f"{pav.nome}: colisão cabo × passiva não verificada ({erro})",
                         None, ORIGEM, pav.id)]
    lajes = {la.nome.strip().upper(): la.id for la in pav.lajes}
    saida = []
    for _cabo, _pos, grupo in agrupar(v.colisoes):
        pior = grupo[0]
        saida.append(av.Aviso(CODIGO, av.ERRO, f"{pav.nome}: {resumo(grupo)}",
                              lajes.get(pior.elemento.strip().upper()), ORIGEM, pav.id,
                              (round(pior.ponto[0], 3), round(pior.ponto[1], 3))))
    return saida
