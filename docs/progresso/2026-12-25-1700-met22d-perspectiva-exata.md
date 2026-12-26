## 25/12/2026 17h00 UTC — MET.22d: perspectivas com a geometria exata

**Pedido do Eng. Rodrigo:** «O 3D gerado não está com geometria realista. Há linhas ausentes. Ela deve representar exatamente a geometria modelada».

- Causa: a perspectiva vinha de um mapa de profundidades, que perdia linhas finas e próximas, e deixava de fora parafusos, porcas, chumbadores, furos e grout.
- `estructo/geometria/linhas_ocultas.py`: cada aresta recortada contra cada face que passa na frente dela. As faces maiores vão primeiro, e o que elas escondem não se compara
  com as miúdas. No edifício do arquivo a perspectiva geral, com todos os parafusos, leva ~13 s.
- A perspectiva geral e as das torres de escada mostram tudo, menos as lajes.
- Chapa dobrada com raio e espessura do nome arredondada: a ponta de que se medem os furos é a aresta entre cantos em esquadro. Antes a faceta do arco podia ser tomada por ela.
- Depois da revisão: lados do tubo redondo (faltavam), boca do tubo e furo oblongo com o contorno real (saíam como círculo falso, e o tubo fora do catálogo pesava como maciço),
  anel do furo só na parede furada e recorte pequeno em face comprida.
- Segunda e terceira revisões: arestas com o vértice exato (um terço dos tubos perdia um lado), janela de cantos arredondados que saía como furo e furo central da chapa redonda.
- Vistas comuns: a junção de linhas repetidas media a distância até a origem da obra, e a limpeza das coladas confundia a linha com a espelhada; as duas apagavam linhas certas. Agora
  comparam as duas linhas entre si (`vista_de_solidos.lado_a_lado`).
- Testes: `tests/test_linhas_ocultas.py` (contas à mão e conferência por amostras) e a dobra em arco em `tests/test_ifc_metalico_met22d.py`.

Ok visual do Eng. Rodrigo nas pranchas (16h28 UTC) e nas perspectivas (17h12 UTC).

Pendências: MET.22e (detalhar ligação, peças e chapas escolhidas) e MET.22f (peças exatas também no 3D do programa).
