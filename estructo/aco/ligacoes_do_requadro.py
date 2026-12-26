"""AS.9u2: a ligação das peças de contorno dos vãos da cobertura, com os esforços do pórtico (D-4040). Sem Qt.

O barrote termina na alma das terças de baixo e de cima; a travessa e a terça cortada, na do barrote. Cada ponta leva a cantoneira de
`ligacao_requadro`, com o parafuso das terças. As pontas de uma abertura têm a mesma espessura de chapa: a menor da lista em que todas passam.
O lado do vão que cai no pórtico não tem barrote: ali a peça se apoia na viga, como as outras terças.
"""
from __future__ import annotations

from collections import defaultdict
from dataclasses import dataclass, replace

import numpy as np

from estructo.aco import ligacao_requadro as lr
from estructo.aco import verificacao_edificio as ve
from estructo.aco.barras import NaoPrevisto
from estructo.aco.materiais import DIAMETROS, Aco
from estructo.aco.materiais import aco as buscar_aco
from estructo.aco.secoes import SecaoAco, secao
from estructo.criterios.catalogo.metalicas import SEM_PARAFUSO
from estructo.modelo import barras_metalicas as bm
from estructo.modelo import perfis_metalicos as pf

ACO = "ASTM A36"
ESPESSURAS = (0.00475, 0.0063, 0.008)
FORA_DO_ESQUADRO = 0.09                      # cosseno: a peça até cerca de 5° da perpendicular ao apoio
MOMENTO_NA_PONTA = 0.02                      # kN·m: acima disto a ponta não conta como articulada
SOBREPOSTAS = "a peça chega perto demais da ponta do barrote e as cantoneiras se sobrepõem: afaste a borda do vão da terça ou encoste-a nela"
SEGURA = "A ligação segura o giro da terça ou do barrote de apoio: a cantoneira e os parafusos levam também o momento da força até o centro de torção dele. Aperte os parafusos na montagem."
NAO_SEGURA = "A ligação não aguenta segurar o giro da terça ou do barrote de apoio. A torção que ela causa está na verificação dele, em «Torção com flexão»."
SO_DOBRADOS = "a ligação do contorno do vão só é calculada entre perfis U e Ue dobrados"


@dataclass
class Encontro:
    peca: object                             # BarraMetalica que termina
    apoio: object                            # e a que passa
    forcas: np.ndarray                       # combinação × (N, na largura, na altura)
    nomes: list[str]
    secoes: tuple[SecaoAco, SecaoAco]        # da peça e do apoio
    acos: tuple[Aco, Aco]
    aberto: bool                             # se a peça chega pelo lado aberto do apoio
    desnivel: float                          # m, do meio da altura do apoio ao da peça, para cima
    ponto: np.ndarray                        # do nó
    perfis: tuple[str, str]                  # da peça e do apoio

    @property
    def nome(self) -> str:
        return f"{self.peca.nome} em {self.apoio.nome}"


class _Leitor:
    def __init__(self, v) -> None:
        self.v, self.j, self.onde = v, v._juncoes, {}
        for k in range(len(v.pecas)):
            for i, e in enumerate(v._estacoes[k][0]):
                self.onde[e.barra] = (k, self.onde.get(e.barra, (k, i))[1], i)
        self.d = v._parafusos_das_tercas()
        self.nos = {n.id: np.array((n.x, n.y, n.z), float) for n in v.snap.nos}

    def encontros(self) -> list[tuple[object, object, Encontro | str]]:
        """(peça que termina, a que a apoia, o encontro ou por que não se calcula), em cada nó a que chega um barrote."""
        j, saida = self.j, []
        nos = dict.fromkeys(j.raiz(n) for p in self.v.pecas if p.tipo == bm.BARROTE for b in p.barras for n in (b.no_i, b.no_j))
        for no in nos:
            por: dict[str, list] = defaultdict(list)
            for b in j.chegam[no]:
                if j.funcao(b) in (bm.BARROTE, "Terça"):
                    por[b.origem[0].elemento_id].append(b)
            barrotes = {i for i, bs in por.items() if j.funcao(bs[0]) == bm.BARROTE}
            passa = next((i for i in barrotes if len(por[i]) > 1), None)
            if passa is None:                                                    # os barrotes terminam na terça
                tercas = sorted((i for i in por if i not in barrotes), key=lambda i: -len(por[i]))
                passa = tercas[0] if tercas else None
                chegam = [i for i in por if i in barrotes]
            else:
                chegam = [i for i in por if i != passa]
            for i in chegam:
                peca, apoio = j.elementos[i], j.elementos.get(passa)
                if passa is None:
                    saida.append((peca, apoio, "o barrote não termina numa terça"))
                elif len(chegam) > 1:
                    saida.append((peca, apoio, "duas peças chegam ao mesmo ponto, uma de cada lado do apoio"))
                elif len(por[i]) > 1:
                    saida.append((peca, apoio, "a peça passa pelo apoio sem terminar nele"))
                else:
                    try:
                        saida.append((peca, apoio, self._ler(no, por[i][0], por[passa][0])))
                    except NaoPrevisto as motivo:
                        saida.append((peca, apoio, str(motivo)))
        return self._sem_sobrepor(saida)

    def _ler(self, no: str, b, do_apoio) -> Encontro:
        j, v = self.j, self.v
        x, altura = (np.array(j.eixos[b.id][q], float) for q in (0, 2))
        eixo, largura, em_pe = (np.array(q, float) for q in j.eixos[do_apoio.id])
        sai = x if j.raiz(b.no_i) == no else -x
        secoes, acos, perfis = [], [], []
        for q in (b, do_apoio):
            peca = v.pecas[self.onde[q.id][0]]
            s, aco = self._dobrado(peca.perfil)
            if peca.motivo:
                raise NaoPrevisto(peca.motivo)
            secoes.append(s)
            acos.append(aco)
            perfis.append(peca.perfil)
        if abs(float(sai @ eixo)) > FORA_DO_ESQUADRO or abs(float(altura @ em_pe)) < 1 - FORA_DO_ESQUADRO:
            raise NaoPrevisto("a peça não chega no esquadro do apoio")
        k, i, f = self.onde[b.id]
        esf = v.esforcos_com_succao(k)[:, i if j.raiz(b.no_i) == no else f]
        momentos = np.abs(esf[:, 3:])
        if v.na_borda:                                                               # AS.9u6: a torção da força horizontal na borda entra em `DosVaos.na_ligacao`
            momentos[:, 0] -= v.na_borda.na_estacao(k, i if j.raiz(b.no_i) == no else f)[3]
        if momentos.max() > MOMENTO_NA_PONTA:
            raise NaoPrevisto("a ponta da peça tem momento e a ligação é articulada: articule a ponta da barra")
        peca, apoio = (j.elementos[q.origem[0].elemento_id] for q in (b, do_apoio))
        cima = em_pe if em_pe[2] >= 0 else -em_pe
        return Encontro(peca, apoio, esf[:, :3], [*v._nomes, *v._nomes_locais], tuple(secoes), tuple(acos),
                         float(sai @ largura) > 0,                                       # a alma do U fica do lado contrário ao da largura
                         round(float((np.array(bm.deslocamento(peca)) - bm.deslocamento(apoio)) @ cima), 4), self.nos[no], tuple(perfis))

    def _dobrado(self, perfil: str) -> tuple[SecaoAco, Aco]:
        if pf.perfil(perfil).familia not in (pf.U_DOBRADO, pf.UE_DOBRADO):
            raise NaoPrevisto(SO_DOBRADOS)
        return secao(perfil), buscar_aco(self.v._v(ve.CRITERIO_DO_ACO[pf.perfil(perfil).familia]))

    def trocar(self, q: Encontro, qual: int, perfil: str) -> Encontro | str:
        """O encontro com outro perfil na peça (`qual` 0) ou no apoio (1), sob as mesmas forças."""
        try:
            s, aco = self._dobrado(perfil)
        except NaoPrevisto as motivo:
            return str(motivo)
        por = lambda lista, novo: tuple(novo if i == qual else x for i, x in enumerate(lista))  # noqa: E731
        return replace(q, secoes=por(q.secoes, s), acos=por(q.acos, aco), perfis=por(q.perfis, perfil))

    def cantoneira(self, q: Encontro, espessura: float) -> lr.Cantoneira:
        return lr.cantoneira(*q.secoes, q.aberto, self.d.diametro, self.d.borda, buscar_aco(ACO), espessura, q.desnivel)

    def _sem_sobrepor(self, lista: list) -> list:
        """Na alma do barrote, a cantoneira da ponta dele e a da peça que chega perto dela não podem ficar no mesmo lugar."""
        prontos, fora = [q for _p, _a, q in lista if isinstance(q, Encontro)], set()
        for ponta in prontos:
            for q in prontos:
                if q.apoio.id != ponta.peca.id or self.d.diametro <= 0:
                    continue
                try:
                    aba = self.cantoneira(ponta, ESPESSURAS[0]).aba_da_peca
                except (NaoPrevisto, ValueError):
                    continue
                ate = aba + (-0.5 if ponta.aberto else 0.5) * ponta.secoes[1].b
                if float(np.linalg.norm(q.ponto - ponta.ponto)) - q.secoes[0].b / 2 < ate + lr.SOBRA:
                    fora |= {id(q), id(ponta)}
        return [(p, a, SOBREPOSTAS if id(q) in fora else q) for p, a, q in lista]

    def verificar(self, q: Encontro, espessura: float, torcao=0.0, segura=None) -> tuple[lr.Cantoneira, dict]:
        """`torcao`: a da ponta da peça, por combinação. `segura`: o momento com que a ligação impede o giro do apoio; as duas pontas da peça o dividem em mais força na altura dela."""
        d, (n, lado, v) = self.d, np.abs(q.forcas.T)
        c = self.cantoneira(q, espessura)
        if segura is None:
            segura = 0.0
        else:
            v = v + 2 * segura / q.peca.comprimento
        return c, lr.verificar(c, q.secoes[0], q.acos[0], q.secoes[1], q.acos[1], d.diametro, d.classe, d.borda, n, lado, v, q.nomes, torcao, segura)


def ligacoes(v) -> list:
    """`v`: o `Verificador` do edifício. Uma `LigacaoVerificada` por abertura e tamanho de cantoneira."""
    return v.torcao_dos_vaos.ligacoes


def do_grupo(nome: str, lista, torcao) -> list:
    """`lista`: [(peça, encontro ou por que não se calcula)] de uma abertura. `torcao`: o `DosVaos`, que fica sabendo que encontros seguram o giro do apoio. A espessura é a menor em
    que todas passam segurando o giro; se nenhuma chega, a torção fica com o apoio. Nos dois casos a ligação leva a que o barrote lhe entrega."""
    leitor, sem_conta, certos = torcao.leitor, defaultdict(list), []
    for peca, q in lista:
        if leitor.d.diametro <= 0:
            sem_conta[f"o critério do parafuso das terças está em «{SEM_PARAFUSO}»"].append(peca)
        elif isinstance(q, str):
            sem_conta[q].append(peca)
        else:
            try:
                leitor.verificar(q, ESPESSURAS[0])
                certos.append(q)
            except (NaoPrevisto, ValueError) as motivo:
                sem_conta[str(motivo)].append(peca)
    torcao.seguram |= {id(q) for q in certos}
    contas = _mais_fina(certos, lambda q, t: leitor.verificar(q, t, torcao.na_ligacao(q), torcao.torque(q)))
    if not all(x.ok for _c, r in contas for x in r.values()):
        torcao.seguram -= {id(q) for q in certos}
        contas = _mais_fina(certos, lambda q, t: leitor.verificar(q, t, torcao.na_ligacao(q)))
    por: dict[tuple, list] = defaultdict(list)                       # as de mesmas medidas, com o desnível que tiverem
    for q, (c, r) in zip(certos, contas, strict=True):
        por[c.medidas, c.entre, q.aberto].append((q, c, r))
    saida = [_juntar(nome, quais, leitor.d, id(quais[0][0]) in torcao.seguram) for quais in por.values()]
    return saida + [ve.LigacaoVerificada(ps[0].id, f"Ligações de {nome}", ve.LIGACAO_DO_VAO, "Cantoneira", ACO, 0.0, (0.0, 0.0), 0.0, (), motivo=motivo,
                                         banzos=tuple(dict.fromkeys(p.id for p in ps[1:])), quantos=len(ps)) for motivo, ps in sem_conta.items()]


def _mais_fina(certos: list, conta) -> list:
    """As contas na menor espessura em que todas passam, ou na que chega mais perto."""
    feitos = []
    for t in ESPESSURAS if certos else ():
        contas = [conta(q, t) for q in certos]
        pior = max((x.aproveitamento for _c, r in contas for x in r.values()), default=0.0)
        if not feitos or pior < feitos[0] - 1e-9:
            feitos = [pior, contas]
        if pior <= 1.0 + 1e-6:
            break
    return feitos[1] if feitos else []


def _juntar(nome: str, grupo, d, segura: bool) -> object:
    """`grupo`: [(encontro, cantoneira, verificações)] com as mesmas medidas."""
    c, quais, pior, quem = grupo[0][1], [(q, r) for q, _c, r in grupo], {}, {}
    for q, r in quais:
        for chave, x in r.items():
            if chave not in pior or x.aproveitamento > pior[chave].aproveitamento:
                pior[chave], quem[chave] = x, q
    verificacoes = ve._em_ordem(pior)
    critico = quem[verificacoes[0].nome] if verificacoes else quais[0][0]
    parafuso = next(n for n, x in DIAMETROS if abs(x - d.diametro) < 1e-9)
    aberto = quais[0][0].aberto
    avisos = (f"Cantoneira de chapa dobrada, na alma das duas peças, com 2 parafusos {d.classe} de {parafuso} em cada aba, a {1000 * c.entre:.0f} mm um do outro e a "
              f"{1000 * c.borda:.0f} mm da borda. A peça para a {1000 * lr.FOLGA:.0f} mm {'das mesas' if aberto else 'da alma'} do apoio.",
              f"Aba de {1000 * c.aba_da_peca:.0f} mm na peça que chega, furos a {1000 * c.excentricidade:.0f} mm da dobra; aba de {1000 * c.aba_do_apoio:.0f} mm no apoio, furos a "
              f"{1000 * c.gramil:.0f} mm.",
              f"Mais solicitada: {critico.nome}. Todas: {'; '.join(q.nome for q, _r in quais)}.",
              SEGURA if segura else NAO_SEGURA)
    ids = tuple(dict.fromkeys(q.peca.id for q in (critico, *(q for q, _r in quais))))
    return ve.LigacaoVerificada(ids[0], f"Ligações de {nome}", ve.LIGACAO_DO_VAO, f"Cantoneira {c.medidas} mm", ACO, c.altura, (0.0, 0.0), 0.0, (),
                                verificacoes=verificacoes, avisos=avisos, banzos=ids[1:], quantos=len(quais),
                                lugares=tuple((q.peca.id, q.apoio.id, x) for q, x, _r in grupo), parafuso=(d.diametro, d.classe, d.borda))
