"""Edifício de exemplo do 3D (tools/exemplo_3d.py): só geometria para teste à mão, sem resultado de engenharia."""
from estructo.cena3d import Cena3D, RendererNulo
from estructo.modelo import arquivo, validar
from tools.exemplo_3d import edificio_exemplo, main, projeto_exemplo


def test_exemplo_valido_sem_erros():
    erros = [p for p in validar(projeto_exemplo()) if p.severidade == "erro"]
    assert erros == []


def test_exemplo_tem_todos_os_tipos_de_elemento_no_3d():
    e = edificio_exemplo()
    c = Cena3D(RendererNulo())
    c.carregar(e)
    tipos = {p.tipo for p in c.prismas()}
    assert {"Pilar", "Viga", "Laje"} <= tipos
    assert len(e.pilares) == 12
    tipo = next(p for p in e.pavimentos if p.tipo == "Tipo")
    assert tipo.repeticoes == 6 and any(l.furos for l in tipo.lajes) and any(l.rebaixo for l in tipo.lajes)


def test_exemplo_grava_e_abre_igual(tmp_path):
    destino = tmp_path / ("exemplo" + arquivo.EXTENSAO)
    assert main(["", str(destino)]) == 0
    aberto = arquivo.abrir(destino)
    e = aberto.edificios[0]
    assert e.nome == "Edifício Exemplo 3D" and len(e.pilares) == 12
    assert sum(len(p.vigas) for p in e.pavimentos) == sum(len(p.vigas) for p in edificio_exemplo().pavimentos)
