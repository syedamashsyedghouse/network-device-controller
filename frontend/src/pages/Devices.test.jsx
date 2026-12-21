import { beforeEach, describe, expect, it, vi } from "vitest";
import { render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { MemoryRouter, Route, Routes, useLocation } from "react-router-dom";
import api from "../api/axios";
import Devices from "./Devices";

vi.mock("../api/axios", () => ({
  default: {
    get: vi.fn(),
    post: vi.fn(),
    delete: vi.fn(),
    put: vi.fn(),
  },
}));

const device = {
  id: 42,
  device_id: "device-42",
  device_name: "Lobby AP",
  management_ip: "192.0.2.42",
  device_type: "AP",
  status: "online",
  config_sync_status: "synced",
};

function RouteState() {
  const location = useLocation();
  return (
    <output data-testid="route-state">
      {location.pathname}|{location.state?.initialConfiguration ? "initial" : "regular"}|{location.state?.notice || ""}
    </output>
  );
}

function renderDevices() {
  return render(
    <MemoryRouter initialEntries={["/devices"]}>
      <Routes>
        <Route path="/devices" element={<Devices />} />
        <Route path="/devices/:id/config" element={<RouteState />} />
      </Routes>
    </MemoryRouter>,
  );
}

describe("Devices page", () => {
  beforeEach(() => {
    vi.clearAllMocks();
    api.get.mockResolvedValue({ data: { devices: [device] } });
  });

  it("shows a registered device and opens a confirmation before deletion", async () => {
    const user = userEvent.setup();
    renderDevices();

    await screen.findByRole("button", { name: "Delete device-42" });
    await user.click(screen.getByRole("button", { name: "Delete device-42" }));

    expect(await screen.findByRole("alertdialog")).toHaveTextContent("device-42");
    expect(api.delete).not.toHaveBeenCalled();
  });

  it("cancels deletion without calling the API", async () => {
    const user = userEvent.setup();
    renderDevices();

    await screen.findByRole("button", { name: "Delete device-42" });
    await user.click(screen.getByRole("button", { name: "Delete device-42" }));
    await user.click(screen.getByRole("button", { name: "Cancel" }));

    expect(screen.queryByRole("alertdialog")).not.toBeInTheDocument();
    expect(api.delete).not.toHaveBeenCalled();
  });

  it("deletes the selected device, refreshes inventory, and displays success", async () => {
    const user = userEvent.setup();
    api.get
      .mockResolvedValueOnce({ data: { devices: [device] } })
      .mockResolvedValueOnce({ data: { devices: [] } });
    api.delete.mockResolvedValue({
      data: { message: "Device deleted successfully" },
    });
    renderDevices();

    await screen.findByRole("button", { name: "Delete device-42" });
    await user.click(screen.getByRole("button", { name: "Delete device-42" }));
    await user.click(await screen.findByRole("button", { name: "Delete device" }));

    await waitFor(() => {
      expect(api.delete).toHaveBeenCalledWith("/api/devices/42");
      expect(api.get).toHaveBeenCalledTimes(2);
    });
    expect(await screen.findByRole("status")).toHaveTextContent(
      "Device deleted successfully",
    );
    expect(screen.queryByRole("link", { name: /device-42/ })).not.toBeInTheDocument();
  });

  it("prevents duplicate deletion requests while the first request is pending", async () => {
    const user = userEvent.setup();
    let resolveDelete;
    api.delete.mockReturnValue(
      new Promise((resolve) => {
        resolveDelete = resolve;
      }),
    );
    renderDevices();

    await screen.findByRole("button", { name: "Delete device-42" });
    await user.click(screen.getByRole("button", { name: "Delete device-42" }));
    const confirmButton = await screen.findByRole("button", { name: "Delete device" });
    await user.click(confirmButton);
    await user.click(confirmButton);
    expect(api.delete).toHaveBeenCalledTimes(1);

    resolveDelete({ data: { message: "Device deleted successfully" } });
    await waitFor(() => expect(api.get).toHaveBeenCalledTimes(2));
  });

  it("displays deletion API errors", async () => {
    const user = userEvent.setup();
    api.get.mockResolvedValue({ data: { devices: [device] } });
    api.delete.mockRejectedValue({
      userMessage: "Controller could not delete this device.",
    });
    renderDevices();
    await screen.findByRole("button", { name: "Delete device-42" });
    await user.click(screen.getByRole("button", { name: "Delete device-42" }));
    await user.click(await screen.findByRole("button", { name: "Delete device" }));

    expect(await screen.findByRole("alert")).toHaveTextContent(
      "Controller could not delete this device.",
    );
  });

  it("validates the onboarding IP and navigates to initial configuration on success", async () => {
    const user = userEvent.setup();
    api.get.mockResolvedValue({ data: { devices: [] } });
    api.post.mockResolvedValue({
      data: { id: 99, message: "Device registered successfully" },
    });
    renderDevices();

    await user.click(await screen.findByRole("button", { name: "Add device" }));
    const ipInput = screen.getByRole("textbox", { name: "Management IP address" });
    expect(ipInput).toBeRequired();
    expect(ipInput.checkValidity()).toBe(false);
    await user.click(screen.getByRole("button", { name: "Discover & register" }));
    expect(api.post).not.toHaveBeenCalled();

    await user.type(ipInput, "192.0.2.99");
    await user.click(screen.getByRole("button", { name: "Discover & register" }));

    expect(await screen.findByTestId("route-state")).toHaveTextContent(
      "/devices/99/config|initial|Device registered successfully Initial configuration is pending.",
    );
    expect(api.post).toHaveBeenCalledWith("/api/devices", {
      management_ip: "192.0.2.99",
    });
  });

  it("shows onboarding API errors without leaving the dialog", async () => {
    const user = userEvent.setup();
    api.get.mockResolvedValue({ data: { devices: [] } });
    api.post.mockRejectedValue({ userMessage: "Device did not respond." });
    renderDevices();

    await user.click(await screen.findByRole("button", { name: "Add device" }));
    await user.type(
      screen.getByRole("textbox", { name: "Management IP address" }),
      "192.0.2.99",
    );
    await user.click(screen.getByRole("button", { name: "Discover & register" }));

    expect(await screen.findByRole("alert")).toHaveTextContent(
      "Device did not respond.",
    );
    expect(screen.getByRole("dialog")).toBeInTheDocument();
  });
});
