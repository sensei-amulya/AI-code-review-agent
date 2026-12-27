import { Component } from "react";
import { Button } from "./Button";
import { Card } from "./Card";

export class ErrorBoundary extends Component {
  constructor(props) {
    super(props);
    this.state = { hasError: false, message: "" };
  }

  static getDerivedStateFromError(error) {
    return {
      hasError: true,
      message: error?.message || "An unexpected rendering error occurred.",
    };
  }

  render() {
    if (this.state.hasError) {
      return (
        <div className="flex min-h-[calc(100vh-53px)] items-center justify-center bg-[var(--bg-canvas)] px-4">
          <Card className="w-full max-w-md p-6 text-center space-y-3">
            <h2 className="text-base font-semibold text-[var(--text-primary)]">
              Something went wrong
            </h2>
            <p className="text-xs text-[var(--text-secondary)]">
              {this.state.message}
            </p>
            <div className="flex justify-center gap-2 pt-2">
              <Button size="sm" onClick={() => window.location.reload()}>
                Reload Page
              </Button>
              <Button
                size="sm"
                variant="secondary"
                onClick={() => {
                  this.setState({ hasError: false, message: "" });
                  window.location.assign("/");
                }}
              >
                Go Home
              </Button>
            </div>
          </Card>
        </div>
      );
    }
    return this.props.children;
  }
}
