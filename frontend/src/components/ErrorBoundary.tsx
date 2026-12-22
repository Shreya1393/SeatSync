import { TriangleAlert } from "lucide-react";
import { Component, type ErrorInfo, type ReactNode } from "react";
import { Alert } from "./ui/alert";
import { Button, buttonVariants } from "./ui/button";

interface Props {
  children: ReactNode;
  /** When this value changes (for example the route), a shown error is cleared. */
  resetKey?: string;
}

interface State {
  error: Error | null;
}

export default class ErrorBoundary extends Component<Props, State> {
  state: State = { error: null };

  static getDerivedStateFromError(error: Error): State {
    return { error };
  }

  componentDidCatch(error: Error, info: ErrorInfo): void {
    console.error("Unhandled UI error:", error, info.componentStack);
  }

  componentDidUpdate(previous: Props): void {
    if (this.state.error && previous.resetKey !== this.props.resetKey) this.setState({ error: null });
  }

  render(): ReactNode {
    if (!this.state.error) return this.props.children;
    return (
      <Alert role="alert" variant="destructive" className="mx-auto mt-8 max-w-xl">
        <TriangleAlert className="mt-0.5 size-5 shrink-0" aria-hidden="true" />
        <div className="grid gap-3">
          <div>
            <h2 className="font-semibold">Something went wrong</h2>
            <p>This page hit an unexpected error. Your data is safe, so you can try again or start over.</p>
          </div>
          <div className="flex flex-wrap gap-3">
            <Button type="button" variant="outline" onClick={() => this.setState({ error: null })}>Try again</Button>
            <a className={buttonVariants({ variant: "ghost" })} href="/">Back to search</a>
          </div>
        </div>
      </Alert>
    );
  }
}
