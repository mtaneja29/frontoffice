import { Layout } from "./components/Layout";
import { DeadlineAudit } from "./pages/DeadlineAudit";
import { Landing } from "./pages/Landing";
import { ModelReport } from "./pages/ModelReport";
import { NotFound } from "./pages/NotFound";
import { Players } from "./pages/Players";
import { TradeLab } from "./pages/TradeLab";
import { useRoute } from "./useRoute";

export function App() {
  const route = useRoute();
  if (route.page === "landing") return <Landing />;
  return (
    <Layout page={route.page}>
      {route.page === "audit" && <DeadlineAudit dealId={route.dealId} />}
      {route.page === "lab" && <TradeLab />}
      {route.page === "players" && <Players playerId={route.playerId} comparedId={route.comparedId} />}
      {route.page === "model" && <ModelReport />}
      {route.page === "unknown" && <NotFound title="Page not found" message="There is no page at this address." />}
    </Layout>
  );
}
