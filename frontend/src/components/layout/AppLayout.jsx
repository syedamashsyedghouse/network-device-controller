import Sidebar from "./Sidebar";
import Header from "./Header";

export default function AppLayout({ title, children }) {
  return (
    <div className="app-shell">
      <Sidebar />
      <div className="app-main">
        <Header title={title} />
        <main className="content">{children}</main>
      </div>
    </div>
  );
}
