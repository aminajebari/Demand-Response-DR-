import { lazy, Suspense } from "react";
import { BrowserRouter, Route, Routes } from "react-router-dom";
import { Layout } from "./components/Layout";
import { Loading, Note } from "./components/ui";

const Overview = lazy(() => import("./pages/Overview"));
const Analytics = lazy(() => import("./pages/Analytics"));
const Segmentation = lazy(() => import("./pages/Segmentation"));
const Recommendations = lazy(() => import("./pages/Recommendations"));
const Campaigns = lazy(() => import("./pages/Campaigns"));
const Tariffs = lazy(() => import("./pages/Tariffs"));
const Portal = lazy(() => import("./pages/Portal"));
const Impact = lazy(() => import("./pages/Impact"));
const Technical = lazy(() => import("./pages/Technical"));

export function AppRoutes() {
  return (
    <Suspense fallback={<Loading />}>
      <Routes>
        <Route element={<Layout />}>
          <Route index element={<Overview />} />
          <Route path="analytics" element={<Analytics />} />
          <Route path="segmentation" element={<Segmentation />} />
          <Route path="recommendations" element={<Recommendations />} />
          <Route path="campaigns" element={<Campaigns />} />
          <Route path="tariffs" element={<Tariffs />} />
          <Route path="portal" element={<Portal />} />
          <Route path="impact" element={<Impact />} />
          <Route path="technical" element={<Technical />} />
          <Route path="*" element={<Note>Page not found.</Note>} />
        </Route>
      </Routes>
    </Suspense>
  );
}

export default function App() {
  return (
    <BrowserRouter>
      <AppRoutes />
    </BrowserRouter>
  );
}
