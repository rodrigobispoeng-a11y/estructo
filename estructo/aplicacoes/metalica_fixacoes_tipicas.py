"""AS.2z6 e AS.2z7: os detalhes típicos de fixação das telhas e dos painéis, um desenho por produto da obra, com as figuras dos manuais de instalação do
fabricante (`modelo.fixacoes_fechamento`) e o quadro dos itens e do consumo. Aqui está o que a obra tem e a montagem da folha; as figuras ficam em
`metalica_fixacoes_telhas`, `metalica_fixacoes_isotelha` e `metalica_fixacoes_paineis`. Medidas em mm. Sem Qt."""
from __future__ import annotations

from estructo.aco.fixadores_telha import barras_da_telha
from estructo.aplicacoes import metalica_fixacoes_isotelha as mi
from estructo.aplicacoes import metalica_fixacoes_paineis as mp
from estructo.aplicacoes import metalica_fixacoes_telhas as mf
from estructo.aplicacoes import metalica_telha_detalhes as mt
from estructo.aplicacoes import metalica_viga_mista as vm
from estructo.aplicacoes.metalica_figuras import ESCALA
from estructo.aplicacoes.metalica_folha import LIGACOES, _documento, _Folha, _mm
from estructo.modelo import arremates_fechamento as ar
from estructo.modelo import conjuntos_metalicos as cj
from estructo.modelo import fixacoes_fechamento as fx
from estructo.modelo import perfis_metalicos as pf

NOME = "Fixações típicas"
LARGURA_MM, ALTURA_MM = 600.0, 430.0                          # no papel, antes de abrir outra fila e outra folha: cabe no A1, ao lado do carimbo
ENTRE_MM, ENTRE_FILAS_MM = 16.0, 16.0
PERFIL_DE_RESERVA = "Ue 150 × 60 × 20 × 2,00"
NO_PISO = 0.05               # m: o pé do painel a menos disto do ponto mais baixo da estrutura está no piso
NO_APOIO, COSTURA, TRANSPASSE, CUMEEIRA = "FIXAÇÃO DA TELHA NO APOIO", "COSTURA DAS TELHAS", "TRANSPASSE DAS TELHAS", "CUMEEIRA LISA DENTADA"
RUFO, DO_ALTO, UM_NO_OUTRO = "RUFO LATERAL", "RUFO DO ALTO DENTADO", "TRANSPASSE DOS RUFOS"
ENCAIXE, TRAPEZOIDAL, POR_DENTRO = "ENCAIXE LONGITUDINAL DAS TELHAS", "CUMEEIRA TRAPEZOIDAL", "ACABAMENTO INTERNO DA CUMEEIRA"
TIPO_A, TIPO_B, DA_FRENTE = "ACABAMENTO LATERAL TIPO A", "ACABAMENTO LATERAL TIPO B", "ACABAMENTO TRAPEZOIDAL NO BEIRAL"
PAINEL, U_DO_PISO, SUSPENSO, TOPO, CANTO, EMENDA = "FIXAÇÃO DOS PAINÉIS", "PÉ DO PAINEL NO PISO", "PONTA DO PAINEL SUSPENSA", "TOPO DO PAINEL", "CANTO EM 90°", "EMENDA COM PERFIL DE ALUMÍNIO"
DA_ABERTURA = "PERFIS DA ABERTURA"
DA_TELHA = {NO_APOIO: mf.no_apoio, COSTURA: mf.costura, TRANSPASSE: mf.transpasse, CUMEEIRA: mf.cumeeira, RUFO: mf.rufo_lateral, DO_ALTO: mf.rufo_do_alto, UM_NO_OUTRO: mf.um_no_outro}
DA_ISOTELHA = {ENCAIXE: mi.encaixe, NO_APOIO: mi.no_apoio, TRANSPASSE: mi.transpasse, TRAPEZOIDAL: mi.cumeeira, POR_DENTRO: mi.por_dentro, TIPO_A: mi.tipo_a, TIPO_B: mi.tipo_b,
               DO_ALTO: mf.rufo_do_alto, DA_FRENTE: mi.da_frente, UM_NO_OUTRO: mi.um_no_outro}
DO_PAINEL = {PAINEL: mp.fixacao, U_DO_PISO: mp.no_chao, SUSPENSO: mp.suspenso, TOPO: mp.topo, CANTO: mp.canto, EMENDA: mp.emenda, DA_ABERTURA: mp.da_abertura}
COLUNAS = (("ITEM", 14), ("DESCRIÇÃO", 76), ("ONDE", 62), ("CONSUMO", 52))


# --- o que a obra tem -----------------------------------------------------------------------------------------------
def grupos(macros) -> list[list]:
    """As macros com telha ou Isofachada, juntas as do mesmo produto e espessura no mesmo lugar (cobertura ou parede)."""
    saida: dict[tuple, list] = {}
    for d in macros:
        if d.macro.tipo != cj.AREA and (mt.tem_onda(d) or fx.com_detalhe(d.p.produto, d.p.variante)):
            saida.setdefault((d.macro.tipo, d.p.produto.nome, d.p.variante.nome), []).append(d)
    return list(saida.values())


def nome(xs, todos) -> str:
    """«Fixações típicas - Trapezoidal 40/980, 0,50 mm», com a macro quando o mesmo produto está na cobertura e na parede."""
    d = xs[0]
    igual = sum((g[0].p.produto.nome, g[0].p.variante.nome) == (d.p.produto.nome, d.p.variante.nome) for g in todos) > 1
    return f"{NOME} - {d.p.produto.nome}, {d.p.variante.nome}" + ((", cobertura" if d.macro.tipo == cj.COBRIR else ", parede") if igual else "")


def _tem(xs, *tipos) -> bool:
    return any(x.tipo in tipos for d in xs for x, _m in d.arremates)


def _emendada(xs) -> bool:
    return any(c.fiada for d in xs for c in d.p.chapas)


def do_apoio(o, *xs):
    """O perfil em que as telhas das macros se apoiam; havendo mais de um, o de mesa mais estreita."""
    achados = [pf.perfil(b.perfil) for d in xs for b in barras_da_telha(o.edificio, d.macro) if b.perfil]
    return min(achados, key=lambda p: p.b, default=None) or pf.perfil(PERFIL_DE_RESERVA)


def no_piso(o, xs) -> bool:
    """O pé dos painéis está no ponto mais baixo da estrutura."""
    base = min((p[2] for b in o.edificio.barras_metalicas for p in (b.inicio, b.fim)), default=0.0)
    for c in o.cena.pecas:
        for corpo in c.corpos:
            base = min(base, float(corpo.caixa[0][2]) / 1000)
    return any(float(f.no_espaco(f.regiao.bounds[0], f.regiao.bounds[1], 0.0)[2]) < base + NO_PISO for d in xs for f in d.p.faces)


def titulos(o, xs) -> list[str]:
    """Os detalhes do produto, pelo que a obra tem."""
    d = xs[0]
    emenda, rufos = _emendada(xs), _tem(xs, ar.LATERAIS, ar.ALTO)
    if fx.do_isofachada(d.p.produto):
        tem = {U_DO_PISO: (piso := no_piso(o, xs)), SUSPENSO: not piso, CANTO: _tem(xs, ar.CANTOS), EMENDA: emenda, DA_ABERTURA: _tem(xs, ar.CONTORNO)}
        return [t for t in DO_PAINEL if tem.get(t, True)]
    tem = {TRANSPASSE: emenda, CUMEEIRA: _tem(xs, ar.CUMEEIRA), RUFO: (lateral := _tem(xs, ar.LATERAIS)), DO_ALTO: _tem(xs, ar.ALTO), UM_NO_OUTRO: rufos, TIPO_A: lateral, TIPO_B: lateral,
           DA_FRENTE: d.macro.tipo == cj.COBRIR}
    tem |= {TRAPEZOIDAL: tem[CUMEEIRA], POR_DENTRO: tem[CUMEEIRA]}
    return [t for t in (DA_ISOTELHA if fx.da_isotelha(d.p.produto) else DA_TELHA) if tem.get(t, True)]


def figuras(produto, xs, perfil) -> tuple[dict, object]:
    """({título: figura(folha, medidas, x0, y0)}, as medidas) do produto."""
    if fx.do_isofachada(produto):
        return DO_PAINEL, mp.Painel(xs, perfil)
    return (DA_ISOTELHA, mi.Isotelha(xs, perfil)) if fx.da_isotelha(produto) else (DA_TELHA, mf.Telha(xs, perfil))


# --- o desenho ------------------------------------------------------------------------------------------------------
def documentos(o, xs, titulo: str, tabela, ordem: int) -> list:
    """O desenho do produto; o que não cabe na altura da folha continua noutro, com o quadro e as notas no último."""
    d = xs[0]
    fazer, medidas = figuras(d.p.produto, xs, do_apoio(o, *xs))
    provas, tamanhos, itens = _Folha(ESCALA), {}, []
    for t in titulos(o, xs):                                 # primeiro para medir
        n = len(provas.objetos)
        itens += [i for i in fazer[t](provas, medidas, 0.0, 0.0) if i not in itens]
        provas.em(0.0, 0.0)
        tamanhos[t] = provas.caixa(provas.objetos[n:])
    mm, filas, resta = provas.mm, [], list(tamanhos)
    while resta:                                             # cada fila leva, na ordem, os que ainda cabem nela
        fila, x = [], 0.0
        for t in list(resta):
            largo = max(tamanhos[t][2] - tamanhos[t][0], mt._largura(t, mt.SUBTITULO_MM) * mm)
            if not fila or x + largo <= LARGURA_MM * mm:
                fila.append((t, x))
                resta.remove(t)
                x += largo + ENTRE_MM * mm
        filas.append(fila)
    folhas, y = [], 0.0
    for fila in filas:
        alto = max(tamanhos[t][3] - tamanhos[t][1] for t, _x in fila) + 12.0 * mm
        if not folhas or -y + alto > ALTURA_MM * mm:
            folhas.append(_Folha(ESCALA))
            folhas[-1].sublinhado(f"{NOME.upper()} - {mt.caixa_alta(d)}" + (" (CONT.)" if len(folhas) > 1 else ""), (0.0, 0.0), "", vm.TITULO_DETALHE_MM, vm.N_TITULO)
            y = -14.0 * mm
        f = folhas[-1]
        for t, x in fila:
            c = tamanhos[t]
            f.sublinhado(t, (x, y))
            fazer[t](f, medidas, x - c[0], y - 9.0 * mm - c[3])
            f.em(0.0, 0.0)
        y -= alto + ENTRE_FILAS_MM * mm
    junto: dict[tuple, list[str]] = {}
    for texto, onde, consumo in itens:
        junto.setdefault((texto, consumo), []).append(onde)
    direita, _fundo = tabela(f, 0.0, y, "ITENS E CONSUMO", COLUNAS,
                       [[str(n), _frase(texto), "; ".join(dict.fromkeys(onde)), consumo] for n, ((texto, consumo), onde) in enumerate(junto.items(), 1)])
    from estructo.aplicacoes.metalica_telhamento import escrever_notas
    escrever_notas(f, notas(o, xs), direita + 12.0 * mm, y)
    return [_documento(f, titulo + (f" ({k + 1})" if k else ""), LIGACOES, ordem + k) for k, f in enumerate(folhas)]


def notas(o, xs) -> list[str]:
    d = xs[0]
    mesa = do_apoio(o, *xs).b
    p = d.p.produto
    saida = [f"Detalhes típicos pelo manual de instalação: {fonte}." if (fonte := fx.fonte(p)) else "Detalhes típicos de catálogo; conferir com o fabricante da telha.",
             "PFS: parafuso autoperfurante com arruela e neoprene. O quadro não soma os fixadores da obra.",
             "Nas perspectivas, os parafusos saem ampliados e levantados do furo."]
    if fx.do_isofachada(p):
        saida += [f"Mesa da longarina: {fx.MESA_DO_PAINEL:.0f} mm ou mais; onde os painéis se emendam, {fx.MESA_NA_EMENDA:.0f} mm.",
                  f"Sem apoio na ponta, o painel passa no máximo {fx.ALEM_DO_PAINEL:.0f} mm da última longarina.",
                  "O desenho do encaixe é esquemático; a forma das bordas do painel é a do fabricante.", "O clipe fica escondido no encaixe: prender antes de montar o painel seguinte."
                  if not fx.rb(p) else "Aplicar três cordões de massa no encaixe antes de montar o painel seguinte."]
        if t := sorted(mp.tampas(mp.Painel(xs, do_apoio(o, *xs)))):
            saida.append(f"VERIFICAR na obra a tampa do perfil da abertura ({' e '.join(_mm(x) for x in t)} mm), com a esquadria, antes de dobrar a chapa.")
        pede = fx.MESA_NA_EMENDA if _emendada(xs) else fx.MESA_DO_PAINEL
        if mesa < pede - 0.1:
            saida.append(f"VERIFICAR: a mesa da longarina tem {_mm(mesa)} mm{' onde os painéis se emendam' if _emendada(xs) else ''}; o manual pede {pede:.0f} mm.")
        if _tem(xs, ar.CANTOS) and (aba := mp.Painel(xs, do_apoio(o, *xs)).aba_do_canto) > fx.CANTONEIRA + 1:
            saida.append(f"O manual usa cantoneira de {fx.CANTONEIRA:.0f} × {fx.CANTONEIRA:.0f} mm no canto; a da obra tem {aba:.0f} mm.")
        return saida
    n = mt.por_telha(d)
    saida.append(f"Mesa do apoio: {fx.MESA:.0f} mm ou mais" + (f"; no transpasse das telhas, {fx.MESA_NO_TRANSPASSE:.0f} mm." if fx.da_isotelha(p) else "."))
    pede = fx.MESA_NO_TRANSPASSE if fx.da_isotelha(p) and _emendada(xs) else fx.MESA
    if mesa < pede - 0.1:
        saida.append(f"VERIFICAR: a mesa do apoio tem {_mm(mesa)} mm{' no transpasse das telhas' if pede > fx.MESA else ''}; o manual pede {pede:.0f} mm.")
    if fx.fonte(p) == fx.TP40 and n != 3:
        saida.append(f"O manual usa 03 parafusos por telha em cada apoio; aqui são {n:02d}, os da conta da sucção do vento.")
    aba = next((1000 * x.aba for d in xs for x, _m in d.arremates if x.tipo in (ar.LATERAIS, ar.ALTO)), 0.0)
    if aba:
        do_manual = "os acabamentos tipos A e B" if fx.da_isotelha(p) and not _tem(xs, ar.ALTO) else f"o rufo de {fx.RUFO_LATERAL[0]:.0f} × {fx.RUFO_LATERAL[1]:.0f} mm"
        saida.append(f"VERIFICAR: os rufos desta obra estão lançados com abas de {_mm(aba)} × {_mm(aba)} mm; aqui está {do_manual} do manual.")
    if d.macro.tipo == cj.COBRIR:
        saida.append("Montar do lado contrário ao do vento que mais sopra, do beiral para a cumeeira. Retirar as limalhas no fim de cada dia.")
    return saida


def _frase(texto: str) -> str:
    """Os nomes que as chamadas põem em maiúsculas, para o quadro."""
    for nome in ("FITA TACKY", "MASSA VEDANTE", "REBITE POP"):
        texto = texto.replace(nome, nome.capitalize())
    return texto.replace("Fita tacky", "Fita Tacky")
