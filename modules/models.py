"""Modelos centrais do gerador de escalas do Ministério Infantil BNTC.

O JSON pode usar os nomes de campo em inglês (name/status/category/etc.),
como no cadastro atual. Os atributos Python mantêm nomes legíveis em português.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date
from typing import Literal, Optional


Status = Literal["active", "inactive"]
Categoria = Literal["adult", "strong"]
Genero = Literal["male", "female"]
Desempenho = Literal["high", "low"]
FuncaoYellow = Literal["responsavel", "auxiliar", "ambos"]
Tipo = Literal["volunteer", "leader"]


@dataclass(slots=True)
class Funcoes:
    red: bool = False
    yellow: Optional[FuncaoYellow] = None
    green: bool = False
    plaquinha: bool = False
    recepcao: bool = False

    def pode_yellow_responsavel(self) -> bool:
        return self.yellow in ("responsavel", "ambos")

    def pode_yellow_auxiliar(self) -> bool:
        return self.yellow in ("auxiliar", "ambos")

    @staticmethod
    def _bool(dados: dict, campo: str) -> bool:
        valor = dados.get(campo, False)
        if not isinstance(valor, bool):
            raise ValueError(f"funcoes.{campo} deve ser true ou false; recebido: {valor!r}")
        return valor

    @staticmethod
    def from_dict(dados: dict) -> "Funcoes":
        if not isinstance(dados, dict):
            raise ValueError("O campo 'funcoes' deve ser um objeto JSON.")

        yellow_raw = dados.get("yellow", False)
        if yellow_raw is True:
            yellow: Optional[FuncaoYellow] = "ambos"
        elif yellow_raw is False or yellow_raw is None:
            yellow = None
        elif yellow_raw in ("responsavel", "auxiliar", "ambos"):
            yellow = yellow_raw
        else:
            raise ValueError(
                "funcoes.yellow deve ser false, true, 'responsavel', 'auxiliar' ou 'ambos'; "
                f"recebido: {yellow_raw!r}"
            )

        return Funcoes(
            red=Funcoes._bool(dados, "red"),
            yellow=yellow,
            green=Funcoes._bool(dados, "green"),
            plaquinha=Funcoes._bool(dados, "plaquinha"),
            recepcao=Funcoes._bool(dados, "recepcao"),
        )


@dataclass(slots=True)
class Voluntario:
    id: int
    nome: str
    status: Status
    categoria: Categoria
    genero: Genero
    desempenho: Desempenho
    funcoes: Funcoes
    tipo: Tipo = "volunteer"
    data_nascimento: Optional[str] = None

    @property
    def ativo(self) -> bool:
        return self.status == "active"

    @property
    def is_lider(self) -> bool:
        return self.tipo == "leader"

    @property
    def is_adulto(self) -> bool:
        return self.categoria == "adult"

    @property
    def is_strong(self) -> bool:
        return self.categoria == "strong"

    @property
    def desempenho_alto(self) -> bool:
        return self.desempenho == "high"

    @property
    def desempenho_baixo(self) -> bool:
        return self.desempenho == "low"

    @staticmethod
    def from_dict(dados: dict) -> "Voluntario":
        if not isinstance(dados, dict):
            raise ValueError("Cada voluntário do JSON deve ser um objeto.")

        # Aceita tanto o cadastro atual em inglês quanto os nomes antigos em português.
        aliases = {
            "nome": dados.get("name", dados.get("nome")),
            "status": dados.get("status"),
            "categoria": dados.get("category", dados.get("categoria")),
            "genero": dados.get("gender", dados.get("genero")),
            "desempenho": dados.get("performance", dados.get("desempenho")),
            "tipo": dados.get("type", dados.get("tipo", "volunteer")),
            "funcoes": dados.get("funcoes", {}),
        }

        obrigatorios = ("id", "nome", "status", "categoria", "genero", "desempenho")
        # A validação abaixo é explícita para produzir mensagens úteis por campo.
        if "id" not in dados:
            raise ValueError(f"Voluntário sem campo 'id': {dados!r}")
        if "funcoes" not in dados:
            raise ValueError(f"Voluntário {dados.get('id')}: campo obrigatório ausente ('funcoes').")
        for campo in obrigatorios[1:]:
            if aliases[campo] is None:
                raise ValueError(
                    f"Voluntário {dados.get('id')}: campo obrigatório ausente ('{campo}')."
                )

        validacoes = {
            "status": ("active", "inactive"),
            "categoria": ("adult", "strong"),
            "genero": ("male", "female"),
            "desempenho": ("high", "low"),
            "tipo": ("volunteer", "leader"),
        }
        for campo, permitidos in validacoes.items():
            if aliases[campo] not in permitidos:
                raise ValueError(
                    f"Voluntário {dados.get('id')} ({aliases['nome']}): valor inválido para "
                    f"'{campo}': {aliases[campo]!r}. Permitidos: {', '.join(permitidos)}."
                )

        try:
            voluntario_id = int(dados["id"])
        except (TypeError, ValueError) as exc:
            raise ValueError(f"ID inválido para voluntário: {dados.get('id')!r}") from exc

        return Voluntario(
            id=voluntario_id,
            nome=str(aliases["nome"]).strip(),
            status=aliases["status"],
            categoria=aliases["categoria"],
            genero=aliases["genero"],
            desempenho=aliases["desempenho"],
            funcoes=Funcoes.from_dict(aliases["funcoes"]),
            tipo=aliases["tipo"],
            data_nascimento=dados.get("date_of_birth", dados.get("data_nascimento")),
        )


@dataclass(slots=True)
class AtribuicaoGreen:
    porta: Voluntario
    brinquedos_casinhas: Voluntario
    escorregadores: Voluntario
    brinquedao: list[Voluntario] = field(default_factory=list)
    apoio: list[Voluntario] = field(default_factory=list)

    def todos(self) -> list[Voluntario]:
        return [
            self.porta,
            self.brinquedos_casinhas,
            self.escorregadores,
            *self.brinquedao,
            *self.apoio,
        ]


@dataclass(slots=True)
class AtribuicaoYellow:
    responsavel: Voluntario
    auxiliar: Voluntario

    def todos(self) -> list[Voluntario]:
        return [self.responsavel, self.auxiliar]


@dataclass(slots=True)
class DomingoEscalado:
    data: date
    numero_domingo: int
    cultos: int
    red: Voluntario
    yellow: AtribuicaoYellow
    green: AtribuicaoGreen
    recepcao: Voluntario
    plaquinha: list[Voluntario] = field(default_factory=list)
    observacoes: list[str] = field(default_factory=list)

    def equipe_salinhas(self) -> list[Voluntario]:
        return [self.red, *self.yellow.todos(), *self.green.todos()]


@dataclass(slots=True)
class Escala:
    ano: int
    mes: int
    domingos: list[DomingoEscalado] = field(default_factory=list)
