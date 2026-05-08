import { useEffect } from "react";
import { Route, Routes } from "react-router-dom";

import { applyTheme } from "./lib/tg";
import { Home } from "./pages/Home";
import { PhotoStudio } from "./pages/PhotoStudio";
import { Copywriter } from "./pages/Copywriter";
import { Infographic } from "./pages/Infographic";
import { Video } from "./pages/Video";
import { TryOn } from "./pages/TryOn";
import { Competitors } from "./pages/Competitors";
import { Wallet } from "./pages/Wallet";
import { History } from "./pages/History";

export function App() {
  useEffect(() => {
    applyTheme();
  }, []);
  return (
    <Routes>
      <Route path="/" element={<Home />} />
      <Route path="/photo" element={<PhotoStudio />} />
      <Route path="/copywriter" element={<Copywriter />} />
      <Route path="/infographic" element={<Infographic />} />
      <Route path="/video" element={<Video />} />
      <Route path="/tryon" element={<TryOn />} />
      <Route path="/competitors" element={<Competitors />} />
      <Route path="/wallet" element={<Wallet />} />
      <Route path="/history" element={<History />} />
    </Routes>
  );
}
