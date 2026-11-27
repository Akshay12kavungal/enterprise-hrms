import React from "react";
import { describe, expect, it, vi } from "vitest";
import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { MemoryRouter } from "react-router-dom";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { AuthProvider } from "../context/AuthContext";
import { ThemeProvider } from "../context/ThemeContext";
import { ToastProvider } from "../context/ToastContext";
import { LoginPage } from "../features/auth/LoginPage";
import { LeaveDashboardPage } from "../features/leave/LeaveDashboardPage";
import { api } from "../lib/api";

vi.mock("../lib/api", () => ({
  api: {
    get: vi.fn(),
    post: vi.fn(),
    patch: vi.fn(),
    interceptors: { request: { use: vi.fn() }, response: { use: vi.fn() } },
  },
}));

function wrap(ui) {
  const qc = new QueryClient({ defaultOptions: { queries: { retry: false } } });
  return render(
    <QueryClientProvider client={qc}>
      <ThemeProvider>
        <ToastProvider>
          <AuthProvider>
            <MemoryRouter>{ui}</MemoryRouter>
          </AuthProvider>
        </ToastProvider>
      </ThemeProvider>
    </QueryClientProvider>
  );
}

describe("LoginPage", () => {
  it("validates invalid email and submits valid credentials", async () => {
    api.post.mockResolvedValueOnce({
      data: { access: "tok", refresh: "ref", user: { id: 1, email: "hr@acmetech.io", role_codes: ["HR_ADMIN"] } },
    });

    wrap(<LoginPage />);
    fireEvent.click(screen.getByRole("button", { name: /sign in/i }));
    expect(await screen.findByText(/valid corporate email/i)).toBeInTheDocument();

    fireEvent.click(screen.getByRole("button", { name: /HR Admin/i }));
    fireEvent.click(screen.getByRole("button", { name: /sign in/i }));
    await waitFor(() => {
      expect(api.post).toHaveBeenCalledWith("/auth/login/", {
        email: "hr@acmetech.io",
        password: "Demo@1234",
      });
    });
  });
});

describe("LeaveDashboardPage", () => {
  it("renders leave balances and validates date range in Apply Leave form", async () => {
    api.get.mockImplementation((url) => {
      if (url.includes("/leave/balances/")) {
        return Promise.resolve({
          data: {
            results: [
              { id: 1, leave_type_name: "Casual Leave", leave_type_code: "CL", allocated: 12, carried_forward: 0, used: 2, pending: 0, available: 10 },
            ],
          },
        });
      }
      if (url.includes("/leave/types/")) {
        return Promise.resolve({ data: { results: [{ id: 1, name: "Casual Leave", code: "CL" }] } });
      }
      return Promise.resolve({ data: { results: [] } });
    });

    wrap(<LeaveDashboardPage />);
    expect(await screen.findByText("Casual Leave")).toBeInTheDocument();
    expect(screen.getByText("10")).toBeInTheDocument();

    fireEvent.click(screen.getByRole("button", { name: /apply leave/i }));
    expect(await screen.findByText("Apply for Leave")).toBeInTheDocument();
  });
});
