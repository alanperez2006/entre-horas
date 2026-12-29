import "@fontsource-variable/source-serif-4";
import "@fontsource-variable/roboto";
import "./globals.css";

export const metadata = {
  title: "Entre Horas · Pronóstico y medición en el Callao",
  description: "Compara la temperatura prevista por Open-Meteo con la registrada en la estación Jorge Chávez.",
};

export default function Layout({ children }) {
  return <html lang="es-PE"><body>{children}</body></html>;
}
