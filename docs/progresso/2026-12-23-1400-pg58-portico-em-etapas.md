## 23/12/2026 — PG.58: o global da OBRA-7 com folga na memória do notebook

- **Problema:** com a PG.57 o global da OBRA-7 termina no notebook (16 GB), mas o pico somado é de 10,6 GB e a memória livre
  chega a quase zero. O processo do pórtico vai a 8,6 GB (na nuvem, 5,3 GB: no Windows a memória liberada no meio da conta
  não volta ao sistema) e o processo principal termina com 8,2 GB.
- **Pórtico em etapas** (`aplicacoes/portico_em_etapas.py`): acima de 200 mil GL o processo do pórtico só coordena. Montar cada
  volta, resolver o principal, o enrijecido e o VTN, e juntar tudo com a 2ª ordem das vigas são processos novos, que leem e
  gravam em arquivo temporário e saem. O principal, o enrijecido e o VTN rodam ao mesmo tempo quando a memória livre dá. O
  Cancelar encerra as etapas junto com o processo que as abriu. `_GrelhasFora` (PG.57) saiu: a espera das grelhas em
  arquivo é agora uma das etapas.
- **Processo principal:** solta o pórtico enquanto os outros processos trabalham com a cópia deles, nas vigas e nas flechas, e
  o relê depois (~8 s). Sem memória para duas cópias, as vigas vão a um processo novo, e não mais ao principal.
- **Diagramas das vigas** (`DiagramaViga.compactar`): os esforços guardados das 408 vigas ficam em matriz até alguém os ler
  (OBRA-7: 0,86 → 0,22 GB no processo principal), com os mesmos números e tipos.
- **Índices guardados no snapshot** (`AnalysisSnapshot.__getstate__`): o pórtico levava no arquivo os índices e as contas que
  quem o fez deixou na instância. Sem eles, cada cópia da OBRA-7 passa de 5,0 para 3,0 GB (arquivo de 1,33 para 1,05 GB) e quem
  a recebe refaz o que usar. A conta de quantas cópias cabem passou de 3 para 4 vezes o arquivo (medido: 3,8).
- **Medida** (nuvem, 16 GB, 3 processos, OBRA-7, 408 vigas, sem detalhamento): 2.468 s (PG.57: 2.670 s) e pico somado de 9,1 GB
  (PG.57: 10,1 GB), com duas cópias do pórtico nas vigas, de até 4,0 GB cada. Até o fim do pórtico, 7,5 GB, quase tudo no
  solver do pórtico (5,0 GB). As 408 vigas são idênticas às da main (`961bb33f921d`). A memória livre nunca ficou abaixo
  de 6,3 GB. No notebook ainda falta medir.
- **A seguir:** o processo principal ainda termina com 5,7 a 6,7 GB.
- **Testes:** `test_portico_em_etapas_pg58.py` (oráculo: o mesmo pórtico resolvido num processo só) e
  `test_diagrama_compacto_pg58.py`; os arquivos de teste dos módulos afetados passaram.
