const pagamento = document.getElementById("id_pagamento");
const parcelas = document.getElementById("id_parcelas");
const previa = document.getElementById("previa-pagamento");
const opcoes = JSON.parse(document.getElementById("opcoes-pagamento").textContent);

function atualizarPrevia() {
    const chave = `${pagamento.value}:${Number(parcelas.value)}`;
    previa.textContent = opcoes[chave] ?? "Confira o número de parcelas para a forma de pagamento.";
}

pagamento.addEventListener("change", atualizarPrevia);
parcelas.addEventListener("input", atualizarPrevia);
atualizarPrevia();
