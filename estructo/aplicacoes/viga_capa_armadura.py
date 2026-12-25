"""A armadura negativa da capa da viga pré-moldada com engaste na ligação (PRE.11b, D-2928): cálculo do modelo. Sem Qt.

As barras são as de cima do dimensionamento da viga, na seção com a capa. Aqui elas são conferidas para a peça: cabem dentro da capa, bastam
na face do pilar com a altura do dente e o concreto da junta, e pelo menos metade atravessa o pilar. Quando não bastam, o dimensionamento
é refeito com o momento negativo majorado. No pilar que segue acima delas, as barras passam por bainhas grauteadas (`modelo.bainhas_da_capa`,
PRE.13b, D-2979), e as do pilar extremo ficam retas, porque o gancho não entra na bainha.
"""
from __future__ import annotations

from dataclasses import dataclass, field, replace

from estructo.concreto import ancoragem as anc
from estructo.concreto.ligacao_viga_pilar import DENTRO_MINIMO
from estructo.geometria.secao_composta import faixas_da_capa
from estructo.modelo import bainhas_da_capa as bc
from estructo.modelo import pecas_pre_moldadas as pc
from estructo.modelo.elementos import NA_MONTAGEM
from estructo.vigas import armacao as am
from estructo.vigas import capa_negativa as cn
from estructo.vigas import detalhamento as dt
from estructo.vigas import dimensionamento as dm
from estructo.vigas import peca_unica as pv
from estructo.vigas import ponta_pre_moldada as pt
from estructo.vigas.esforcos import ELU

FOLGA = 1.01                        # o que a majoração do momento passa do necessário
TENTATIVAS = 6
POSITIVO_QUE_AVISA = 0.05           # do maior positivo da viga


@dataclass(frozen=True)
class ApoioDaCapa:
    nome: str
    msd: float                      # kN·m, negativo, sem sinal
    b: float                        # m
    d: float                        # m, com a altura do dente
    fck: float                      # MPa, na compressão
    necessaria: float               # cm²
    adotada: float
    posicoes: tuple                 # ((x da face esquerda da faixa das barras, altura desde o fundo da peça, φ em mm, marca), ...) m
    largura: float                  # m, da faixa das barras


@dataclass
class CapaArmada:
    viga_id: str
    pavimento_id: str
    dimensionamento: dm.ResultadoViga
    armacao: am.ArmacaoViga         # só as barras de cima
    apoios: list[ApoioDaCapa]
    pecas: list
    h_peca: float                   # m
    fck: float                      # MPa, da capa
    estribo_mm: float
    avisos: list[str]
    bainhas: list = field(default_factory=list)      # [`BainhaDaCapa`], em cada repetição da planta

    def na_peca(self, peca) -> tuple:
        """As duas seções de `DadosViga.negativas`, na ordem das pontas da peça."""
        entrada, (x0, sa, sb) = self.dimensionamento.entrada, peca.no_eixo
        saida = []
        for s in (sa, sb):
            apoio = min(entrada.apoios, key=lambda a: abs(a.centro - s))
            a = next((x for x in self.apoios if x.nome == apoio.nome), None)
            saida.append((a.b, a.d, a.fck) if a else (min(x.b for x in self.apoios), min(x.d for x in self.apoios), self.fck))
        return tuple(saida)


def armar(projeto, edificio, viga, pecas, vp, phi_t: float) -> CapaArmada:
    from estructo.vigas import processamento as pr
    if vp.dimensionamento is None or vp.armacao is None:
        raise pv.PecaNaoAtende(f"armadura da capa: {vp.erro or vp.erro_calculo or 'viga sem dimensionamento'}")
    par = pr.parametros_armacao(projeto, edificio, viga)
    res, arm, avisos, fator = vp.dimensionamento, vp.armacao, [], 1.0
    for _ in range(TENTATIVAS):
        apoios, pedido = _conferir(viga, pecas, vp, res, arm, par, phi_t)
        if pedido <= 0.0:
            break
        fator = max(fator, pedido) * FOLGA
        res = dm.dimensionar_viga(vp.entrada, _majorado(vp.esforco, fator), vp.dimensionamento.parametros)
        arm = am.armar_viga(res, par)
    else:
        raise pv.PecaNaoAtende("a armadura da capa não basta na ligação com o pilar")
    if not apoios:
        raise pv.PecaNaoCoberta("a ligação só tem momento positivo, e a capa não arma esse lado")
    if fator > 1.0 and getattr(viga, "edicoes_armadura", None):
        avisos.append("a armadura de cima editada não basta na ligação com o pilar e foi refeita pelo cálculo")
    pav = next(p for p in edificio.pavimentos if any(v.id == viga.id for v in p.vigas))
    de_cima = [b for b in arm.barras if b.face == am.SUPERIOR]
    bainhas, com_bainha, das_bainhas = _bainhas(projeto, edificio, viga, pav, pecas, res.entrada, apoios)
    retas, da_ancoragem = _sem_gancho(edificio, de_cima, res.entrada, [a for a in apoios if a.nome in com_bainha])
    so_de_cima = am.ArmacaoViga(arm.viga, retas, [], [], [], [], arm.aco, arm.aco_estribo,
                                grampos_ancoragem=[g for g in arm.grampos_ancoragem if g.face == am.SUPERIOR])
    so_de_cima.numerar()
    por_barra = {arm.marca(b): so_de_cima.marca(x) for b, x in zip(de_cima, retas, strict=True)}
    apoios = [replace(a, posicoes=tuple((x, y, phi, por_barra[n]) for x, y, phi, n in a.posicoes)) for a in apoios]
    # os da viga saem com o detalhe por viga: os da armadura de cima (ancoragem, cobertura) vêm para cá
    avisos += dict.fromkeys(a for a in [*arm.avisos, *am.cobertura(arm.barras, res)] if am.SUPERIOR in a)
    avisos += _avisos(edificio, viga, pav, pecas, vp, res, apoios) + das_bainhas + da_ancoragem
    return CapaArmada(viga.id, pav.id, res, so_de_cima, apoios, list(pecas), _altura_da_peca(pecas), float(edificio.fck_do_pavimento(pav)),
                      phi_t, avisos, bainhas)


def _bainhas(projeto, edificio, viga, pav, pecas, ent, apoios) -> tuple[list, set[str], list[str]]:
    """(bainhas das barras nos pilares, nomes dos apoios com elas, avisos)."""
    corpo = max((t for p in pecas for t in p.trechos), key=lambda t: t.s1 - t.s0)
    faixa, us = faixas_da_capa(viga, corpo.poligono)[0], [u for u, _v in corpo.poligono]
    meio = (faixa[0] + faixa[1]) / 2.0 - (min(us) + max(us)) / 2.0
    furo = pc._criterio("pre_moldados_furo_pino", edificio, getattr(projeto, "criterios", ()) or ())
    saida, com_bainha, avisos = [], set(), []
    for a in apoios:
        dele, novos = bc.no_apoio(edificio, pav, viga, ent, a, _altura_da_peca(pecas), meio, furo)
        saida += dele
        com_bainha |= {a.nome} if dele else set()
        avisos += novos + [f"{x} (pilar {a.nome})" for x in bc.conferir(dele)]
        extremo = a.nome in (ent.apoios[0].nome, ent.apoios[-1].nome)
        if dele and extremo and len({b.cota for b in dele if b.posicao == dele[0].posicao}) < len(edificio.instancias_de(pav.id)):
            avisos.append(f"o pilar {a.nome} não tem bainha em todos os pavimentos desta planta, e as barras da capa saem retas em todos: no pavimento sem ela, "
                          "ancore a ponta ou separe-o da planta repetida")
    return saida, com_bainha, avisos


def _sem_gancho(edificio, barras, ent, apoios) -> tuple[list, list[str]]:
    """(as barras, retas nas pontas que acabam numa bainha, aviso da que não ancora reta). Ancoragem no graute, da face do pilar à ponta (9.4.2.5)."""
    saida, avisos = [], []
    for b in barras:
        for a in apoios:
            onde = next(x for x in ent.apoios if x.nome == a.nome)
            for gancho, ponta, reto in (("gancho_e", b.s0, onde.s1 - b.s0), ("gancho_d", b.s1, b.s1 - onde.s0)):
                if not getattr(b, gancho) or not onde.s0 - 1e-6 <= ponta <= onde.s1 + 1e-6:
                    continue
                b = replace(b, **{gancho: 0.0})
                pilar = next(q for q in edificio.pilares if q.nome == a.nome)
                fck = min(cn.FCK_GRAUTE, float(pilar.fck or edificio.pre_moldado.pilar.fck))
                pede = anc.lb_nec(fck, b.phi, min(a.necessaria / a.adotada, 1.0)) / 1000.0
                if pede > reto + 1e-6:
                    avisos.append(f"no pilar {a.nome}, a barra ø {b.phi:g} da capa pede {pede * 100:.0f} cm retos dentro da bainha e só tem {reto * 100:.0f} cm: "
                                  "use barras mais finas, alargue o pilar ou prenda a ponta com placa e porca na face de fora")
        saida.append(b)
    return saida, list(dict.fromkeys(avisos))


def _altura_da_peca(pecas) -> float:
    return max(t.v1 for p in pecas for t in p.trechos) - min(t.v0 for p in pecas for t in p.trechos)


def _majorado(esforco, fator: float):
    """Os momentos negativos do ELU vezes `fator`; o cortante fica."""
    return replace(esforco, diagramas=tuple(replace(d, m=tuple(min(m, m * fator) for m in d.m)) if d.tipo == ELU else d
                                            for d in esforco.diagramas))


def _conferir(viga, pecas, vp, res, arm, par, phi_t: float) -> tuple[list[ApoioDaCapa], float]:
    """(os apoios com momento negativo, quanto majorar o momento da viga para o cálculo dela pedir a armadura que falta; 0 = nada falta).
    A razão é com a armadura calculada, e não com a adotada: com a mínima governando, só passa a mudar acima dela."""
    ent, fck_peca = res.entrada, res.parametros.fck
    h_peca, topo = _altura_da_peca(pecas), ent.h
    corpo = max((t for p in pecas for t in p.trechos), key=lambda t: t.s1 - t.s0)
    faixas = faixas_da_capa(viga, corpo.poligono)
    largura = min(min(f[1] - f[0] for f in faixas), ent.largura_das_barras(ent.b, False))
    c = res.parametros.cobrimento * 100.0
    vibrador, saida, pedido = par.vibrador_na(am.SUPERIOR), [], 0.0
    # os momentos são sempre os da viga, sem a majoração
    negativos = {f.rotulo: f.resultado for f in vp.dimensionamento.flexao if not f.resultado.positivo}
    for a in ent.apoios:
        na_face = max((-d.valor("m", s, lado) for d in vp.esforco.do_tipo(ELU) for s, lado in ((a.s0, "esq"), (a.s1, "dir"))
                       if ent.s_inicio - 1e-6 <= s <= ent.s_fim + 1e-6), default=0.0)
        if na_face <= 1e-3:
            continue
        calculo = negativos.get(f"Apoio {a.nome}")
        msd = max(na_face, abs(calculo.md) / 100.0 if calculo else 0.0)
        barras = [b for b in arm.barras if b.face == am.SUPERIOR and b.s0 - 1e-6 <= a.centro <= b.s1 + 1e-6]
        barras.sort(key=lambda b: (b.papel != am.PRINCIPAL, -(b.s1 - b.s0)))
        uma_a_uma = [b for b in barras for _ in range(b.qtd)]
        if len(uma_a_uma) < 2:
            raise pv.PecaNaoAtende(f"nenhuma barra da capa atravessa o apoio {a.nome}")
        try:
            r = dt.arranjar(len(uma_a_uma), max(b.phi for b in uma_a_uma), largura * 100.0, c, phi_t, par.brita, vibrador)
        except dt.ErroDetalhamento as erro:
            raise pv.PecaNaoAtende(f"as barras da capa no apoio {a.nome} não cabem na largura dela ({erro}): "
                                   "alargue a alma da peça ou a da capa") from erro
        if max(p.prof + p.phi / 20.0 for p in r.barras) > (topo - h_peca) * 100.0 + 1e-6:
            raise pv.PecaNaoAtende(f"as barras negativas do apoio {a.nome} não cabem na capa, em {r.camadas} "
                                   f"{'camada' if r.camadas == 1 else 'camadas'}: aumente a altura ou a largura dela")
        posicoes = tuple((x / 100.0, topo - prof / 100.0, b.phi, arm.marca(b))
                         for (x, prof), b in zip(am._posicoes_no_corte(r), uma_a_uma))
        principais = [(topo - y, pt.area(phi)) for (_x, y, phi, _n), b in zip(posicoes, uma_a_uma) if b.papel == am.PRINCIPAL]
        adotada = sum(s for _p, s in principais)
        if adotada <= 0.0:
            raise pv.PecaNaoAtende(f"nenhuma barra principal da capa atravessa o apoio {a.nome}")
        alma, altura = _na_ligacao(pecas, a, ent, h_peca)
        d = altura + (topo - h_peca) - sum(p * s for p, s in principais) / adotada
        fck = min(fck_peca, cn.FCK_GRAUTE)
        f = cn.flexao(msd, alma, d, fck)
        if f is None:
            raise pv.PecaNaoAtende(f"ligação no apoio {a.nome}: MSd = {msd:.0f} kN·m passa do que a seção resiste sem aço comprimido, com "
                                   f"d = {d * 100:.0f} cm")
        saida.append(ApoioDaCapa(a.nome, msd, alma, d, fck, f.area, adotada, posicoes, largura))
        if f.area > adotada:
            pedido = max(pedido, f.area / (calculo.as_calc if calculo and calculo.as_calc > 0.0 else adotada))
    return saida, pedido


def _na_ligacao(pecas, apoio, ent, h_peca: float) -> tuple[float, float]:
    """(largura, altura) m das pontas das peças que chegam ao apoio: a menor alma e, com dente, a altura dele."""
    largura, altura = ent.alma(ent.b), h_peca
    for p in pecas:
        _x0, sa, sb = p.no_eixo
        for s, dente, trecho in ((sa, p.dentes[0], p.trechos[0]), (sb, p.dentes[1], p.trechos[-1])):
            if abs(s - apoio.centro) <= max(apoio.largura, 0.05):
                altura = min(altura, dente[1] if dente else trecho.h)
    return largura, altura


def _avisos(edificio, viga, pav, pecas, vp, res, apoios) -> list[str]:
    ent, saida = res.entrada, []
    fora = [n for n, f in _fracoes(edificio, viga, pav, ent, apoios) if f < DENTRO_MINIMO - 1e-9]
    if fora:
        saida.append(f"menos da metade das barras da capa atravessa o pilar em {', '.join(fora)} (NBR 9062:2017, 5.1.2.9): estreite a "
                     "faixa das barras ou alargue o pilar")
    excedidas = [s for s in getattr(vp.fissuracao, "excedidas", ()) if s.face == am.SUPERIOR]
    if excedidas:
        pior = max(excedidas, key=lambda s: s.wk)
        saida.append(f"abertura de fissuras na capa, {pior.rotulo}: {pior.wk:.2f} mm, maior que {pior.resultado.wk_lim:.1f} mm".replace(".", ","))
    maior = max((max(d.m) for d in vp.esforco.do_tipo(ELU)), default=0.0)
    # o da face e o do eixo: na ponta articulada, só o da face passa de zero, e a ligação não leva momento
    positivo = [(max(min(d.valor("m", s, lado), d.valor("m", a.centro, lado)) for d in vp.esforco.do_tipo(ELU)), a.nome)
                for a in ent.apoios for s, lado in ((a.s0, "esq"), (a.s1, "dir")) if ent.s_inicio - 1e-6 <= s <= ent.s_fim + 1e-6]
    m, nome = max(positivo, default=(0.0, ""))
    if m > POSITIVO_QUE_AVISA * maior:
        saida.append(f"momento positivo de {m:.0f} kN·m na ligação do apoio {nome}, e nenhuma barra de baixo atravessa a junta: articule a "
                     "ligação ou detalhe a parte de baixo dela à parte")
    if viga.capa_ligacao == NA_MONTAGEM:
        saida.append("viga solidarizada na montagem: a ligação antes da capa endurecer não está no desenho da armadura da capa")
    return saida


def _fracoes(edificio, viga, pav, ent, apoios) -> list[tuple[str, float]]:
    """[(pilar, parte das barras da capa que o atravessa)]."""
    from estructo.geometria.solidos import faixa_viga
    from estructo.vigas.entrada import PILAR, figuras_ativas
    # a direção e o ponto são os do trecho do eixo no apoio: a viga pode dobrar em planta
    contornos = {f.nome: f.contorno_abaixo or f.contornos[0] for f in figuras_ativas(edificio, pav.id) if f.tipo == "Pilar" and f.contornos}
    no_apoio, saida = {a.nome: a for a in ent.apoios}, []
    for a in apoios:
        if no_apoio[a.nome].tipo != PILAR or a.nome not in contornos:
            continue
        (x0, y0), (ux, uy), _dobra = bc.no_eixo(ent, no_apoio[a.nome])

        def lado(q, x0=x0, y0=y0, ux=ux, uy=uy):
            return (q[0] - x0) * -uy + (q[1] - y0) * ux
        da_viga = [lado(q) for q in faixa_viga((x0, y0), (x0 + ux, y0 + uy), float(viga.b), viga.alinhamento, float(viga.excentricidade))]
        t = [lado(q) - (min(da_viga) + max(da_viga)) / 2.0 for q in contornos[a.nome]]
        saida.append((a.nome, cn.fracao_no_pilar([p[0] for p in a.posicoes], a.largura, (min(t), max(t)))))
    return saida
