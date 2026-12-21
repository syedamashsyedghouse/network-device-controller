import Header from "./Header";

export default function AppLayout({ children }) {
  return (
    <div className="app-shell">
      <Header />
      <main className="content">{children}</main>
      <footer className="app-footer">
        <span>Network Controller</span>
        <span>Network operations workspace</span>
      </footer>
    </div>
  );
}
