import { describe, expect, it } from "vitest";
import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { MemoryRouter, Route, Routes } from "react-router-dom";
import Header from "./Header";

function renderHeader(route = "/devices") {
  return render(
    <MemoryRouter initialEntries={[route]}>
      <Header />
      <Routes>
        <Route path="/" element={<p>Overview route</p>} />
        <Route path="/devices" element={<p>Devices route</p>} />
        <Route path="/monitoring" element={<p>Monitoring route</p>} />
      </Routes>
    </MemoryRouter>,
  );
}

describe("Header navigation", () => {
  it("marks the current route active and navigates from the mobile menu", async () => {
    const user = userEvent.setup();
    renderHeader();

    const devicesLink = screen.getByRole("link", { name: "Devices" });
    expect(devicesLink).toHaveClass("active");
    expect(screen.getByRole("link", { name: "Overview" })).toHaveAttribute(
      "href",
      "/",
    );
    expect(screen.getByText("Devices route")).toBeInTheDocument();

    const toggle = screen.getByRole("button", { name: "Open navigation" });
    await user.click(toggle);
    expect(toggle).toHaveAttribute("aria-expanded", "true");

    await user.click(screen.getByRole("link", { name: "Monitoring" }));
    expect(screen.getByText("Monitoring route")).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "Open navigation" })).toHaveAttribute(
      "aria-expanded",
      "false",
    );
  });
});
