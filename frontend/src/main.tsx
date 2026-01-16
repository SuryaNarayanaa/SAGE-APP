import { StrictMode } from "react"
import { createRoot } from "react-dom/client"
import { ConvexClientProvider } from "./providers/ConvexClientProvider"
import { AuthProvider } from "./providers/AuthProvider"

import "./index.css"
import App from "./App.tsx"

createRoot(document.getElementById("root")!).render(
  <StrictMode>
    <ConvexClientProvider>
      <AuthProvider>
        <App />
      </AuthProvider>
    </ConvexClientProvider>
  </StrictMode>
)
