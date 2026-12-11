package io.github.marinalivias.oinc_widget;

import android.content.Context;
import android.content.pm.ShortcutInfo;
import android.content.pm.ShortcutManager;
import android.graphics.drawable.Icon;
import android.os.Build;

import androidx.annotation.NonNull;

import java.util.Collections;

import io.flutter.embedding.engine.plugins.FlutterPlugin;

public class OincWidgetPlugin implements FlutterPlugin {
    @Override
    public void onAttachedToEngine(@NonNull FlutterPluginBinding binding) {
        criarAtalho(binding.getApplicationContext());
    }

    @Override
    public void onDetachedFromEngine(@NonNull FlutterPluginBinding binding) {}

    private static void criarAtalho(Context contexto) {
        if (Build.VERSION.SDK_INT < Build.VERSION_CODES.N_MR1) {
            return;
        }
        try {
            ShortcutManager gerenciador = contexto.getSystemService(ShortcutManager.class);
            if (gerenciador == null) {
                return;
            }
            ShortcutInfo atalho = new ShortcutInfo.Builder(contexto, "novo_gasto")
                .setShortLabel("Novo gasto")
                .setLongLabel("Registrar um gasto")
                .setIcon(Icon.createWithResource(contexto, R.drawable.oinc_porco))
                .setIntent(Atalhos.abrirNovoGasto(contexto))
                .build();
            gerenciador.setDynamicShortcuts(Collections.singletonList(atalho));
        } catch (RuntimeException ignorado) {
        }
    }
}
