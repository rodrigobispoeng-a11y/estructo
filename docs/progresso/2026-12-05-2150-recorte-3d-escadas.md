## 05/12/2026 — Recorte 3D das escadas: volume correto e E1 do Guilherme-Anna (fila da Interface fluida, item 1)

Pedido do Eng. Rodrigo (cartão, 05/12): corrigir agora o recorte 3D das escadas. **Muda valor: volume e peso próprio
das escadas.**

Causas achadas (`estructo/geometria/recorte_malha.py`):
1. A limpeza dos restos do Clipper (`CleanPolygon`, 2 µm) cruzava duas arestas nos pedaços com arestas a menos de
   1 µm uma da outra (tampa da escada na viga de apoio). O corte de orelhas devolvia, sem erro, triângulos sobrepostos
   (área a mais) ou recusava o pedaço (E1 do Guilherme-Anna). Agora a triangulação é conferida pela área e, se não
   bate, o pedaço sai pela decomposição em trapézios dos anéis brutos do Clipper (`triangulacao.trapezios`, de Berg
   et al., cap. 6), que é exata. O pedaço que já triangulava certo fica bit a bit igual.
2. Duas vigas encostadas de topo atravessadas pela escada deixavam a tampa da face comum (malha aberta, E1 do
   Guilherme-Anna). A face comum agora não tem tampa; duas faces do mesmo lado continuam com uma tampa só.
3. O volume da malha recortada era tirado com a origem do edifício: as frestas de µm do arredondamento pesavam pela
   distância (≈1e-5 m³ por lance). Agora a origem é o centro do sólido.

Oráculo (à mão, no teste): lance do Tipo do edifício-modelo, V = 1,2 × (A − S) = 1,435122 m³. Antes 1,43107 m³,
agora 1,43512 m³. A estimativa de 1,4465 m³ «por fatias» anotada no HANDOFF não se confirma (o valor à mão é 1,435122 m³).

Medido:
- Edifício-modelo (versão de 05/12 00h35): escadas 8,62123 → 8,64148 m³ (+0,020 m³, +0,23 %; +0,5 kN de peso
  próprio no edifício). Viga alavanca igual (0,57812 m³). Versão antiga do edifício-modelo: igual a antes.
- Guilherme-Anna (backup da importação, fora do repositório): a E1 recorta (1,19862 m³ de 1,24237 m³ sem recorte),
  malha fechada (soma dos vetores área ≤ 8e-6 m²), 0,33 s. Integração independente por raios verticais com passo
  2,5 mm: 1,1989 m³ (o mesmo método erra 1e-4 m³ na escada sem recorte).

Testes: `test_lance_da_escada_cortado_na_viga_e_na_laje_de_apoio`,
`test_dois_cortadores_encostados_de_topo_nao_deixam_tampa_interna` (test_recorte_malha) e
`test_corte_de_orelhas_errava_a_area_da_tampa_da_escada`, `test_trapezios_*`,
`test_robusto_igual_ao_corte_de_orelhas_quando_ele_acerta` (test_triangulacao). 106 arquivos de teste de escada,
recorte e volumes passam.

Pendência: nenhuma (ver a atualização abaixo).

Atualização (05/12, 22h): o #938 mesclou; o modo tolerante (`recortar_encontros(tolerante=True)`, `FALHAS_3D`) saiu,
porque a E1 do Guilherme-Anna recorta sem erro (`recortar_encontros` do edifício inteiro passa). A tela volta a usar
o mesmo recorte de volumes, cargas e IFC.
