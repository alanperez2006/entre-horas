import "@fontsource-variable/source-serif-4";
import "@fontsource-variable/roboto";
import "./globals.css";

export const metadata = {
  title: "Entre Horas · Pronóstico y medición en el Callao",
  description: "Compara cada pronóstico a 24, 48 y 72 horas con la temperatura registrada en el aeropuerto Jorge Chávez.",
};

export default function Layout({ children }) {
  return <html lang="es-PE"><body>{children}</body></html>;
}
