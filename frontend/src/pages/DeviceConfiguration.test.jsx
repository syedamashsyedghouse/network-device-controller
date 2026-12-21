import { beforeEach, describe, expect, it, vi } from "vitest";
import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { MemoryRouter, Route, Routes } from "react-router-dom";
import api from "../api/axios";
import DeviceConfiguration from "./DeviceConfiguration";

vi.mock("../api/axios", () => ({
  default: {
    get: vi.fn(),
    post: vi.fn(),
    delete: vi.fn(),
    put: vi.fn(),
  },
}));

const device = {
  id: 7,
  device_id: "ap-7",
  management_ip: "192.0.2.7",
  status: "online",
};

const initialConfig = {
  device_id: "ap-7",
  device_name: null,
  mac_address: null,
  ssid: null,
  vlan_id: null,
  location: null,
  device_type: null,
  config_version: 0,
  applied_config_version: 0,
  config_sync_status: "out_of_sync",
};

const configuredConfig = {
  ...initialConfig,
  device_name: "Lobby AP",
  mac_address: "AA:BB:CC:DD:EE:FF",
  ssid: "Office",
  vlan_id: 100,
  location: "Floor 1",
  device_type: "AP",
  config_version: 1,
};

function renderConfiguration({ desired = initialConfig, initial = true } = {}) {
  api.get.mockImplementation((path) => {
    if (path === "/api/devices/7") return Promise.resolve({ data: device });
    if (path === "/api/devices/7/config") {
      return Promise.resolve({ data: desired });
    }
    if (path === "/api/devices/7/config/actual") {
      return Promise.resolve({ data: desired });
    }
    throw new Error(`Unexpected API request: ${path}`);
  });

  return render(
    <MemoryRouter
      initialEntries={[
        {
          pathname: "/devices/7/config",
          state: initial ? { initialConfiguration: true } : null,
        },
      ]}
    >
      <Routes>
        <Route path="/devices/:id/config" element={<DeviceConfiguration />} />
      </Routes>
    </MemoryRouter>,
  );
}

describe("Device configuration page", () => {
  beforeEach(() => {
    vi.clearAllMocks();
  });

  it("shows all initial configuration fields and allows configuring later", async () => {
    const user = userEvent.setup();
    renderConfiguration();

    expect(await screen.findByRole("dialog")).toBeInTheDocument();
    for (const label of [
      "Device Name",
      "MAC Address",
      "SSID",
      "VLAN ID",
      "Location",
      "Device Type",
    ]) {
      expect(screen.getByLabelText(label)).toBeInTheDocument();
    }
    expect(
      screen.queryByRole("heading", { name: "Apply configuration" }),
    ).not.toBeInTheDocument();

    await user.click(screen.getByRole("button", { name: "Configure later" }));
    expect(screen.queryByRole("dialog")).not.toBeInTheDocument();
    expect(
      await screen.findByRole("heading", { name: "Apply configuration" }),
    ).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "Apply Configuration" })).toBeInTheDocument();
  });

  it("keeps the existing editor available and handles configuration success", async () => {
    const user = userEvent.setup();
    api.put.mockResolvedValue({
      data: {
        message: "Configuration synchronized",
        delivery: { success: true, applied_version: 2 },
      },
    });
    renderConfiguration({ desired: configuredConfig, initial: false });

    expect(await screen.findByRole("heading", { name: "Apply configuration" })).toBeInTheDocument();
    await user.click(screen.getByRole("button", { name: "Apply Configuration" }));

    expect(api.put).toHaveBeenCalledWith(
      "/api/devices/7/config",
      expect.objectContaining({
        device_id: "ap-7",
        device_name: "Lobby AP",
        vlan_id: 100,
      }),
    );
    expect(await screen.findByRole("status")).toHaveTextContent(
      "Configuration synchronized",
    );
  });

  it("displays configuration API failures", async () => {
    const user = userEvent.setup();
    api.put.mockRejectedValue({ userMessage: "Device is unavailable." });
    renderConfiguration({ desired: configuredConfig, initial: false });

    await user.click(await screen.findByRole("button", { name: "Apply Configuration" }));
    expect(await screen.findByRole("alert")).toHaveTextContent(
      "Device is unavailable.",
    );
  });
});
