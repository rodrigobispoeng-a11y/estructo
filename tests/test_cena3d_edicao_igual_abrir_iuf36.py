"""IU.F36 (fluidez, 11/12/2026): editar com o 3D aberto dá os mesmos prismas exibidos que abrir o projeto de novo.

Oráculo: a própria cena carregada do zero (`Cena3D.carregar`) no estado do edifício depois da edição; e, depois do
desfazer, a cena do começo. Antes, o elemento editado saía e voltava no fim da ordem dos prismas, a ordem dos cortadores
mudava e os furos da laje recortada vinham noutra ordem (mesma geometria, prisma diferente; 4 lajes nervuradas do
OBRA-7 a cada pilar movido). No edifício pequeno do teste o Clipper devolve os furos na mesma ordem de qualquer jeito: a
guarda é a ordem dos elementos na cena, que decide a ordem dos cortadores."""
import pyclipper

from estructo.cena3d import Cena3D
from estructo.geometria import encontros
from estructo.geometria.solidos import Prisma
from estructo.modelo import Edificio, Pavimento
from estructo.modelo import comandos as cm
from estructo.modelo import elementos as el
from estructo.modelo.elementos import Laje, Pilar, sincronizar_lances


def _edificio():
    terreo = Pavimento("Térreo", 0.0, 3.0, "Térreo")
    tipo = Pavimento("Tipo", 3.0, 3.0, "Tipo")
    e = Edificio("T", "Residencial", pavimentos=[terreo, tipo, Pavimento("Cobertura", 6.0, 3.0, "Cobertura")])
    for nome, x, y in (("P1", 1.5, 2.0), ("P2", 4.5, 1.0), ("P3", 3.0, 3.0), ("P4", 0.8, 1.0), ("P5", 5.2, 3.2)):
        p = Pilar(nome, x=x, y=y, nasce_pavimento_id=terreo.id, morre_pavimento_id=tipo.id)
        el.converter_pilar_antigo(e, p)
        sincronizar_lances(e, p)
        for lc in p.lances:
            lc.b, lc.h = 0.20, 0.40
        e.pilares.append(p)
    for pav in (terreo, tipo):
        pav.lajes.append(Laje(f"L{pav.nome}", contorno=[(0.0, 0.0), (6.0, 0.0), (6.0, 4.0), (0.0, 4.0)],
                              espessura=0.12))
    return e


def _furos_da_cena(cena):
    return {pid: p.furos for pid, p in cena.exibidos.items() if p.tipo == "Laje"}


def test_mover_e_desfazer_igual_a_abrir_de_novo():
    e = _edificio()
    cena = Cena3D()
    cena.carregar(e)
    inicio = dict(cena.exibidos)
    assert any(len(f) == 5 for f in _furos_da_cena(cena).values())      # os cinco pilares furam a laje
    for pilar in e.pilares:                    # o primeiro, o do meio e o último da ordem
        dif = cm.mover(e, [pilar.id], 0.05, 0.02)
        cm.aplicar(e, dif)
        cena.aplicar(dif)
        de_novo = Cena3D()
        de_novo.carregar(e)
        assert cena.exibidos == de_novo.exibidos
        inv = dif.inversa()
        cm.aplicar(e, inv)
        cena.aplicar(inv)
        assert cena.exibidos == inicio
        assert list(cena.por_elemento) == list(_ordem(e))          # cada elemento no lugar dele


def _ordem(e):
    c = Cena3D()
    c.carregar(e)
    return c.por_elemento


def test_recorte_com_muitos_furos_em_metros_como_antes():
    """`_pedacos` converte os anéis do Clipper de uma vez acima de 64 pontos: o mesmo `x / ESCALA` do Python."""
    furos = tuple(((0.1 + 0.3 * i + 1e-7 * j, 0.1), (0.3 + 0.3 * i, 0.1), (0.3 + 0.3 * i, 0.3 + 1e-6 * i),
                   (0.1 + 0.3 * i, 0.3)) for i in range(30) for j in (0,))
    laje = Prisma("l", "L", "Laje", "pav", 1, ((0, 0), (10, 0), (10, 1), (0, 1)), furos, 0, 0.1)
    pilar = Prisma("p", "P", "Pilar", "pav", 1, ((9.5, 0.5), (9.7, 0.5), (9.7, 0.7), (9.5, 0.7)), (), -1, 1)
    feito = encontros.recortar(laje, [pilar])
    pc = pyclipper.Pyclipper()
    pc.AddPath(encontros._int(laje.contorno), pyclipper.PT_SUBJECT, True)
    for f in laje.furos:
        pc.AddPath(encontros._int(f), pyclipper.PT_SUBJECT, True)
    pc.AddPath(encontros._int(pilar.contorno), pyclipper.PT_CLIP, True)
    arvore = pc.Execute2(pyclipper.CT_DIFFERENCE, pyclipper.PFT_EVENODD, pyclipper.PFT_NONZERO)
    oraculo = []                                # a conversão de antes, anel por anel
    pilha = list(arvore.Childs)
    while pilha:
        no = pilha.pop()
        if no.IsHole:
            continue
        oraculo.append((encontros._real(no.Contour), tuple(encontros._real(f.Contour) for f in no.Childs)))
    assert encontros._pedacos(arvore) == oraculo
    assert len(feito) == 1 and len(feito[0].furos) == 31
