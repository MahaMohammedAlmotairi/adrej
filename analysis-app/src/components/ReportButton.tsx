import { FileText } from 'lucide-react'
import { ROUTES } from '../config/routes'
import { strings } from '../config/strings'
import { Button } from './Button'

/**
 * Opens the readiness report of one completed analysis (/reports/:id), where it can be printed or saved as PDF.
 * Shown at the end of the results and of a completed analysis page.
 */
export function ReportButton({ analysisId }: { analysisId: string }) {
  return (
    <div>
      <Button to={ROUTES.report(analysisId)} icon={<FileText aria-hidden className="size-4" />}>
        {strings.report.open}
      </Button>
    </div>
  )
}
