import { StrictMode } from "react"
import { createRoot } from "react-dom/client"
import { BrowserRouter } from "react-router-dom"
import { AuthProvider } from "./providers/AuthProvider"
import { ConvexClientProvider } from "./providers/ConvexClientProvider"

import "./index.css"
import App from "./App.tsx"

createRoot(document.getElementById("root")!).render(
  <StrictMode>
    <BrowserRouter>
      <AuthProvider>
        <ConvexClientProvider>
          <App />
        </ConvexClientProvider>
      </AuthProvider>
    </BrowserRouter>
  </StrictMode>
)
