## 14/12/2026 — EM.19 Planta da folha não refeita com o modelo igual

Continuação do EM.16–EM.18, pedido do Eng. Rodrigo (14/12): cortar o tempo da emissão até as metas do cartão de 14/12
(OBRA-3 ≤ 10 s, OBRA-7 ≤ 45 s, no máximo 3 GB além da obra aberta).

Medida por folha da OBRA-7 (um processo, 208 s de processador): as 15 folhas de fôrmas levam 140 s, dos quais ~91 s
são o refazer da planta antes de gravar (desenhar a planta ~8 s e, quando sai «diferente», a troca ~4 s). Nas 5
plantas de fôrmas trocadas a cada emissão, 3 eram o mesmo desenho com ruído na 11ª casa (33474,99999999999 × 33475,0
num vértice de hachura); 2 mudaram de verdade (o modelo da obra gerada é de antes de outras mudanças).

O que mudou:
- `planta_folha.entrada_do_modelo(projeto, edificio, extra)`: a marca do modelo de onde a tela refaz os desenhos das
  folhas (o projeto e o edifício sem `documentos`, `folhas`, `vistas_folha` e `vistas_salvas`, a versão do programa e
  a tabela de camadas das Configurações), contada uma vez por emissão (OBRA-7 ~0,4 s). `chave_de_entrada` soma o
  tipo, o pavimento, a escala da vista, a locação da folha e a largura do corte.
- O refazer (na tela, `refazer_plantas_das_folhas`, e nos processos, `emitir._refazer_aqui`) não refaz o desenho com
  a mesma marca; o que refaz grava a marca (`trocar_dxf(entrada=)`, ou só a marca, `marcar_entrada`, quando saiu
  igual). Qualquer mudança no modelo muda a marca de todos (conservador). Trocar a escala ou a largura na folha tira a
  marca. A planta gerada pelo «Gerar detalhamento» não ganha marca (o modelo muda depois dela no próprio gerar:
  cotas, cortes); a 1ª emissão refaz e marca.
- Processos da emissão (`_memoria_da_obra_mb`): a conta da meta de 3 GB usa a menor memória da janela vista na obra.
  Depois da 1ª emissão a janela fica com ~1,9 GB (era 0,9), mas cada processo segue com ~1,2 GB; a regra
  (1,3 × a janela) caía para 1 processo e a 2ª emissão levava 134 s. Agora 2 processos, 54 s, pico +2,3 GB.
- Assinatura do desenho (`_assinatura_das`) com os números a 6 casas (inteiro e real iguais) e as hachuras de arestas
  pelos valores das arestas: antes, o `repr` delas trazia o endereço do objeto e a hachura de arestas nunca era «a
  mesma». A assinatura gravada leva a versão da conta (`VERSAO_ASSINATURA`); a de antes é relida do texto uma vez.

Medida (nuvem, 4 processadores, xvfb, sem perfilador, a máquina mais lenta hoje que na medida do EM.16), OBRA-7 com
2 processos, intercaladas: main 89,2 e 102,3 s; EM.19 1ª emissão 98,0 e 97,1 s, 2ª emissão (modelo igual) 58,7 e
52,5 s, pico +2,3 a +3,3 GB. OBRA-3 (3 processos): main 12,6 s; EM.19 13,3 s e 10,3 s. Arquivos: OBRA-7 266 e
OBRA-3 66 iguais aos da main nas duas emissões (DXF entidade por entidade; PDF fora a data e o ID); avisos iguais.

Pendências: a 1ª emissão depois de gerar ainda refaz tudo; o PDF das plantas de fôrmas (blocos explodidos no
desenho do PDF) é o maior custo que sobra nas folhas de fôrmas.
