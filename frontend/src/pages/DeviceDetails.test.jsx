import { beforeEach, describe, expect, it, vi } from "vitest";
import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { MemoryRouter, Route, Routes } from "react-router-dom";
import api from "../api/axios";
import DeviceDetails from "./DeviceDetails";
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
  config_version: 1,
  applied_config_version: 1,
  config_sync_status: "synced",
  consecutive_failures: 0,
  last_seen: "2026-12-21 06:00:00",
};

function renderDetails() {
  return render(
    <MemoryRouter initialEntries={["/devices/42"]}>
      <Routes>
        <Route path="/devices/:id" element={<DeviceDetails />} />
        <Route path="/devices" element={<Devices />} />
      </Routes>
    </MemoryRouter>,
  );
}

describe("Device details deletion", () => {
  beforeEach(() => {
    vi.clearAllMocks();
    api.get.mockImplementation((path) => {
      if (path === "/api/devices/42") return Promise.resolve({ data: device });
      if (path === "/api/devices/42/history") {
        return Promise.resolve({ data: { history: [] } });
      }
      if (path === "/api/devices") {
        return Promise.resolve({ data: { devices: [] } });
      }
      throw new Error(`Unexpected API request: ${path}`);
    });
  });

  it("returns to the refreshed inventory after deleting the open device", async () => {
    const user = userEvent.setup();
    api.delete.mockResolvedValue({
      data: { message: "Device deleted successfully" },
    });
    renderDetails();

    await user.click(await screen.findByRole("button", { name: "Delete" }));
    await user.click(await screen.findByRole("button", { name: "Delete device" }));

    expect(api.delete).toHaveBeenCalledWith("/api/devices/42");
    expect(await screen.findByRole("heading", { name: "Devices" })).toBeInTheDocument();
    expect(await screen.findByRole("status")).toHaveTextContent(
      "Device deleted successfully",
    );
  });
});
