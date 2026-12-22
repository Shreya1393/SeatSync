import { Toaster } from "sonner";
import { useTheme } from "../theme/ThemeProvider";

export default function AppToaster() {
  const { theme } = useTheme();
  return <Toaster theme={theme} position="top-right" richColors closeButton />;
}
