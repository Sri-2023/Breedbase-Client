// A file the chat offers from the /bin/chat_downloads.py: a chip that opens a preview window. Nothing is downloaded until
// the user presses the download button. With using the default elements from the chainlit such as cl.File it would automatically download the file when we just click on the file. Which sometimes, it not worth
// instead each user would lieke to see the preview of the file before downloading. Therefore, props: names, url, rowCount, columns, rows (the first few rows only)
// Sizes are inline styles: chainlit ships prebuilt Tailwind CSS, so classes it does not use itself (max-h-[60h]),
// max-w-5xl, break-all) do not exist for custome elements

import { Button } from '@/components/ui/button'
import {
  Dialog,
  DialogClose,
  DialogContent,
  DialogDescription,
  DialogFooter,
  DialogHeader,
  DialogTitle,
  DialogTrigger,
} from '@/components/ui/dialog'

import { Table, TableBody, TableCell, TableHead, TableHeader, TableRow } from '@/components/ui/table'
import { Download, FileSpreadsheet } from 'lucide-react'

export default function TableFile() {
  const rowCount = props.rowCount.toLocaleString()
  const rowsWord = props.rowCount === 1 ? 'row' : 'rows'
  const shown = props.rows.length
  const description =
    shown < props.rowCount
      ? `First ${shown.toLocaleString()} of ${rowCount} rows. Download has every row.`
      : `${rowCount} ${rowsWord}.`

  return (
    <Dialog>
      <DialogTrigger asChild>
        <Button variant="outline" className="h-auto gap-2 py-2" data-testid="table-file-chip">
          <FileSpreadsheet className="h-4 w-4 shrink-0" />
          <span className="truncate"> {props.name}</span>
          <span className="text-muted-foreground">
            {' '}
            {rowCount} {rowsWord}{' '}
          </span>
        </Button>
      </DialogTrigger>
      <DialogContent style={{ maxWidth: 'min(64rem, 95vw)' }}>
        <DialogHeader>
          <DialogTitle style={{ wordBreak: 'break-all' }}>{props.name}</DialogTitle>
          <DialogDescription>{description}</DialogDescription>
        </DialogHeader>
        <div className="overflow-auto rounded-md border" style={{ maxHeight: '60vh' }}>
          <Table>
            <TableHeader>
              <TableRow>
                {props.columns.map((column, i) => (
                  <TableHead key={i} className="whitespace-nowrap">
                    {column}
                  </TableHead>
                ))}
              </TableRow>
            </TableHeader>
            <TableBody>
              {props.rows.map((row, r) => (
                <TableRow key={r}>
                  {row.map((cell, c) => (
                    <TableCell key={c} className="whitespace-nowrap">
                      {cell}
                    </TableCell>
                  ))}
                </TableRow>
              ))}
            </TableBody>
          </Table>
        </div>
        <DialogFooter>
          <DialogClose asChild>
            <Button variant="outline">Close</Button>
          </DialogClose>
          <Button asChild>
            <a href={props.url} download={props.name}>
              <Download className="mr-2 h-4 w-4" />
              Download
            </a>
          </Button>
        </DialogFooter>
      </DialogContent>
    </Dialog>
  )
}
