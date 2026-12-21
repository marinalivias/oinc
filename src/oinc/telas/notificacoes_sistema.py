import sqlite3
import zlib
from datetime import date

import flet as ft

from oinc import preferencias
from oinc.servicos.avisos import avisos, lembretes, lidos
from oinc.telas.componentes import janela_dialogo, notificar

COR = "#D9577A"


def numero(chave: str) -> int:
    return zlib.crc32(chave.encode()) & 0x7FFFFFFF


class NotificacoesSistema:
    def __init__(self, page: ft.Page, con: sqlite3.Connection, ao_tocar):
        import flet_notifications as ftn

        self.ftn = ftn
        self.page = page
        self.con = con
        self.ocupado = False
        self.erro: str | None = None
        self.servico = ftn.Notifications(
            android_default_icon="ic_stat_oinc",
            on_tap=lambda e: ao_tocar(e.payload),
        )
        canal = ftn.NotificationChannel(
            id="lembretes",
            name="Lembretes de contas",
            description="Contas fixas e faturas perto do vencimento",
            importance=ftn.AndroidImportance.HIGH,
        )
        self.opcoes = ftn.NotificationOptions(android=ftn.AndroidOptions(channel=canal, color=COR, auto_cancel=True))

    async def preparar(self) -> None:
        if self.ocupado:
            return
        self.ocupado = True
        try:
            if not await self.servico.are_notifications_enabled() and not preferencias.ler().get("notificacoes_pedidas"):
                preferencias.salvar("notificacoes_pedidas", True)
                await self.servico.request_permissions()
            await self.agendar()
            await self.mostrar_urgentes()
            self.erro = None
        except Exception as erro:
            self.erro = f"{type(erro).__name__}: {erro}"
            notificar(self.page, "Não consegui ativar as notificações", "Veja em Mais > Notificações", "urgente", segundos=8)
        finally:
            self.ocupado = False

    async def agendar(self) -> None:
        await self.servico.cancel_all_pending()
        for lembrete in lembretes(self.con)[:40]:
            await self.servico.schedule(
                numero(lembrete.chave),
                when=lembrete.quando,
                title=lembrete.titulo,
                body=lembrete.texto,
                payload=lembrete.chave.rsplit(":", 1)[0],
                options=self.opcoes,
            )

    async def mostrar_urgentes(self) -> None:
        hoje = date.today().isoformat()
        mostradas = preferencias.ler().get("notificacoes_mostradas") or {}
        marcados = lidos()
        for aviso in avisos(self.con):
            if not aviso.urgente or aviso.chave in marcados or mostradas.get(aviso.chave) == hoje:
                continue
            await self.servico.show(numero(aviso.chave), title=aviso.titulo, body=aviso.texto, payload=aviso.chave, options=self.opcoes)
            mostradas[aviso.chave] = hoje
        preferencias.salvar("notificacoes_mostradas", {k: v for k, v in mostradas.items() if v == hoje})

    async def abrir_painel(self) -> None:
        try:
            ativas = await self.servico.are_notifications_enabled()
        except Exception as erro:
            ativas = False
            self.erro = f"{type(erro).__name__}: {erro}"
        try:
            agendadas = len(await self.servico.get_pending())
        except Exception:
            agendadas = 0
        estado = ft.Text(
            "Ativadas para o Oinc" if ativas else "Desativadas: libere nas configurações do celular",
            color=None if ativas else ft.Colors.ERROR,
        )
        linhas = [
            estado,
            ft.Text(f"{agendadas} lembretes agendados para os próximos vencimentos", size=12, color=ft.Colors.ON_SURFACE_VARIANT),
            ft.Text(
                "Se os lembretes só chegam com o app aberto, deixe a bateria do Oinc sem restrição nas configurações do celular.",
                size=12,
                color=ft.Colors.ON_SURFACE_VARIANT,
            ),
        ]
        if self.erro:
            linhas.append(ft.Text(f"Último erro: {self.erro}", size=12, color=ft.Colors.ERROR, selectable=True))

        async def testar(_):
            try:
                if not await self.servico.are_notifications_enabled():
                    await self.servico.request_permissions()
                await self.servico.show(1, title="Oinc", body="As notificações estão funcionando.", options=self.opcoes)
                await self.agendar()
                notificar(self.page, "Notificação de teste enviada", "Confira o painel do celular")
            except Exception as erro:
                self.erro = f"{type(erro).__name__}: {erro}"
                notificar(self.page, "Não deu para enviar", self.erro[:90], "urgente", segundos=8)

        async def configuracoes(_):
            try:
                await self.servico.open_settings()
            except Exception:
                pass

        self.page.show_dialog(
            janela_dialogo(
                modal=True,
                title=ft.Text("Notificações"),
                content=ft.Container(ft.Column(linhas, spacing=8, tight=True), width=420),
                actions=[
                    ft.TextButton("Configurações", on_click=configuracoes),
                    ft.TextButton("Fechar", on_click=lambda _: self.page.pop_dialog()),
                    ft.FilledButton("Testar", on_click=testar),
                ],
            )
        )
        self.page.update()

    def ao_mudar_estado(self, e) -> None:
        if e.state in (ft.AppLifecycleState.HIDE, ft.AppLifecycleState.PAUSE):
            self.page.run_task(self.agendar_em_silencio)

    async def agendar_em_silencio(self) -> None:
        try:
            await self.agendar()
        except Exception:
            pass
