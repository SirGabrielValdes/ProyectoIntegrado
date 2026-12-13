import { useCallback, useEffect, useState } from "react";
import { FlatList, Pressable, RefreshControl, ScrollView, Text, View } from "react-native";
import { api } from "../api";
import { color } from "../tema";
import { Cargando, Chip, Tarjeta, s } from "../ui";

const FILTROS = [
  ["mios", "Asignados a mí", "?asignados=1"],
  ["todos", "Todos", ""],
  ["EN_PROCESO", "En proceso", "?estado=EN_PROCESO"],
  ["REALIZADO", "Realizados", "?estado=REALIZADO"],
];

export default function Lista({ usuario, abrir, recargar }) {
  const [filtro, setFiltro] = useState("mios");
  const [datos, setDatos] = useState(null);
  const [error, setError] = useState("");
  const [refrescando, setRefrescando] = useState(false);

  const cargar = useCallback(async () => {
    setError("");
    try {
      const q = FILTROS.find((f) => f[0] === filtro)[2];
      const d = await api("compromisos/" + q);
      setDatos(d.resultados);
    } catch (e) {
      if (e.estado !== 401) setError(e.error);
    }
  }, [filtro]);

  useEffect(() => {
    setDatos(null);
    cargar();
  }, [cargar, recargar]);

  async function refrescar() {
    setRefrescando(true);
    await cargar();
    setRefrescando(false);
  }

  return (
    <FlatList
      contentContainerStyle={{ padding: 16 }}
      data={datos || []}
      keyExtractor={(c) => String(c.id)}
      refreshControl={<RefreshControl refreshing={refrescando} onRefresh={refrescar} colors={[color.rojo]} />}
      ListHeaderComponent={
        <View>
          {usuario ? <Text style={[s.meta, { marginBottom: 10 }]}>{usuario.nombre} · {usuario.rol}</Text> : null}
          <ScrollView horizontal showsHorizontalScrollIndicator={false} style={{ marginBottom: 12 }}>
            {FILTROS.map(([id, texto]) => {
              const activo = filtro === id;
              return (
                <Pressable
                  key={id}
                  accessibilityRole="button"
                  accessibilityState={{ selected: activo }}
                  onPress={() => setFiltro(id)}
                  style={{ paddingHorizontal: 14, paddingVertical: 8, borderRadius: 999, marginRight: 8, borderWidth: 1, borderColor: activo ? color.rojo : "#BDBDBD", backgroundColor: activo ? color.rojo : color.blanco }}
                >
                  <Text style={{ color: activo ? color.blanco : color.tinta, fontWeight: "600" }}>{texto}</Text>
                </Pressable>
              );
            })}
          </ScrollView>
          {error ? <Text style={[s.error, { marginBottom: 12 }]}>{error}</Text> : null}
          {datos === null && !error ? <Cargando texto="Cargando compromisos…" /> : null}
          {datos && !datos.length ? <Text style={[s.ayuda, { textAlign: "center", padding: 24 }]}>No hay compromisos con este filtro.</Text> : null}
        </View>
      }
      renderItem={({ item: c }) => (
        <Pressable onPress={() => abrir(c.id)} accessibilityRole="button" accessibilityLabel={`${c.codigo} ${c.titulo}, ${c.estado_texto}`}>
          <Tarjeta>
            <View style={{ flexDirection: "row", justifyContent: "space-between", alignItems: "center" }}>
              <Text style={s.codigo}>{c.codigo}</Text>
              <Chip estado={c.estado} texto={c.estado_texto} />
            </View>
            <Text style={s.titulo}>{c.titulo}</Text>
            <Text style={s.meta}>Solicitante: {c.solicitante}</Text>
            <Text style={s.meta}>Responsable: {c.responsable} · {c.delegacion}</Text>
          </Tarjeta>
        </Pressable>
      )}
    />
  );
}
