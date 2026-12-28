## 28/12/2026 — AS.2p: peso dos degraus nas escadas do IFC

- O peso dos degraus, do piso do patamar e das outras chapas soldadas na escada lida do IFC entra como carga permanente nas longarinas. Antes o programa só avisava o peso.
- Os degraus iguais e no mesmo passo são uma faixa em cada longarina; o que não segue o passo fica como carga concentrada, no lugar dele.
- Na revisão do arquivo, a carga que veio dele acompanha os degraus novos; a mudada no programa fica. O edifício já lido não ganha a carga sozinho, e sai um aviso com o peso.
- Conferido nas oito escadas de um IFC de obra: o peso nas barras é o das chapas do arquivo, com 1 kg de diferença no máximo.
- Testes: metade em cada longarina, alavanca da chapa em balanço, espelho preso no degrau, patamar, concreto da bandeja, reações do pórtico e revisões do arquivo, com as contas à mão.
- Fila: na barra que a revisão do arquivo passa a dar a partir da outra ponta (edifício girado no programa), a carga lançada pelo usuário e as articulações não trocam de ponta
  (já era assim); a peça de um perfil só com chapas pesadas; a sobrecarga continua por conta do usuário.
